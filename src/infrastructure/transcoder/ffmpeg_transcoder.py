"""FFmpeg transcoder implementation."""

import os
import stat
import subprocess
import shutil
from typing import List

from domain.ports.transcoder import Transcoder
from domain.ports.hardware_info import HardwareInfo

from domain.models.transcoding import Transcoding
from domain.constants.hardware import HardwareBackend
from domain.ports.logger import AppLogger


class FFmpegTranscoder(Transcoder):
    """FFmpeg-based transcoder implementation for a specific video transcoding."""

    def __init__(
        self,
        transcoding: Transcoding,
        hardware_info: HardwareInfo,
        logger: AppLogger,
        hw_transcoding: bool = True,
    ):
        """
        Initializes the FFmpeg transcoder for a specific video transcoding.

        Args:
            transcoding: Transcoding object containing all necessary information
            hardware_info: Hardware information to determine acceleration method
            logger: Application logger
            hw_transcoding: User preference for hardware acceleration. When False, software
                encoding is forced regardless of available hardware. When True, the detected
                backend is used (falls back to software if none is available).
        """

        self.transcoding: Transcoding = transcoding
        self.hardware_info: HardwareInfo = hardware_info
        self.logger: AppLogger = logger

        # Reconcile user preference with system capability:
        # hw_transcoding=False always forces software; hw_transcoding=True uses whatever
        # the system has (from_hardware_acceleration returns NONE when nothing is detected).
        if hw_transcoding:
            self.hardware_backend: HardwareBackend = (
                HardwareBackend.from_hardware_acceleration(
                    hardware_info.video_acceleration
                )
            )
        else:
            self.hardware_backend = HardwareBackend.NONE

        # Get video encoder (already handles hardware vs software)
        self.video_encoder: str = transcoding.configuration.video_codec.encoder(
            hardware_backend=self.hardware_backend
            if self.hardware_backend != HardwareBackend.NONE
            else None
        )

        # Get audio encoder
        self.audio_encoder: str = transcoding.configuration.audio_codec.encoder()

    def transcode(self) -> bool:
        """
        Transcodes the video using ffmpeg with configured parameters.

        FFmpeg writes to a temporary file next to the preview, which replaces it only
        once complete: a failed or interrupted run leaves the existing preview intact.

        Returns:
            True if transcoding succeeded, False otherwise
        """
        if not shutil.which("ffmpeg"):
            return False

        # Build ffmpeg command using internal configuration
        cmd = self._build_ffmpeg_command()

        try:
            subprocess.run(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True
            )
            self._publish_output()
            return True
        except subprocess.CalledProcessError as e:
            error_output = (
                e.stderr.decode("utf-8", errors="replace")
                if e.stderr
                else "No error output available"
            )
            self.logger.warning(
                f"FFmpeg transcoding failed for {self.transcoding.original_video.path}:"
            )
            self.logger.warning(error_output)
            return False
        except OSError as error:
            self.logger.warning(
                f"Could not produce {self.transcoding.transcoded_video.path}: {error}"
            )
            return False
        finally:
            # Also reached when a shutdown signal interrupts FFmpeg.
            if os.path.exists(self._temporary_path):
                os.remove(self._temporary_path)

    @property
    def _temporary_path(self) -> str:
        """Path FFmpeg writes to; same directory, so the final rename is atomic."""
        root, extension = os.path.splitext(self.transcoding.transcoded_video.path)
        return f"{root}.tmp{extension}"

    def _publish_output(self) -> None:
        """Moves the finished file over the preview, keeping its owner and permissions."""
        output_path = self.transcoding.transcoded_video.path
        try:
            previous = os.stat(output_path)
            # Mode and owner go first: they decide who can read the file, and must
            # not be lost if the extended attributes copystat adds cannot be copied.
            os.chmod(self._temporary_path, stat.S_IMODE(previous.st_mode))
            os.chown(self._temporary_path, previous.st_uid, previous.st_gid)
            shutil.copystat(output_path, self._temporary_path)
            # copystat brings the old modification time along; this file is new.
            os.utime(self._temporary_path)
        except OSError as error:
            self.logger.warning(
                f"Could not copy the permissions of {output_path}: {error}"
            )
        os.replace(self._temporary_path, output_path)

    @staticmethod
    def _rational(framerate) -> str:
        """
        Renders a frame rate as the exact `numerator/denominator` FFmpeg accepts.

        The members are stored as fractions, so an NTSC rate is written as
        `30000/1001`. Rendering it as a decimal would leave FFmpeg to re-derive a
        rational from a rounded number, and truncating it to an integer — which is
        what this code used to do — turned every 29.97 target into 29.
        """
        value = framerate.value
        return f"{value.numerator}/{value.denominator}"

    def _framerate_arguments(self) -> List[str]:
        """Returns the `-r` arguments, or none at all when passing the source through."""
        framerate = self.transcoding.configuration.video_framerate
        if framerate is None:
            return []

        return ["-r", self._rational(framerate)]

    def _fps_mode(self) -> str:
        """Chooses FFmpeg's frame-rate mode, the modern replacement for `-vsync`."""
        return (
            "passthrough"
            if self.transcoding.configuration.video_framerate is None
            else "cfr"
        )

    def _build_ffmpeg_command(self) -> List[str]:
        """
        Builds ffmpeg command for transcoding using configuration from Transcoding object.

        Supports 4 modes:
        - QSV (Intel Quick Sync Video)
        - VAAPI (Video Acceleration API)
        - V4L2M2M (Video4Linux2 Memory-to-Memory for ARM)
        - Software (no hardware acceleration)
        """
        cmd = ["ffmpeg", "-hide_banner", "-y"]

        # Build video-specific command based on hardware backend
        if self.hardware_backend == HardwareBackend.QSV:
            cmd.extend(self._build_qsv_command())
        elif self.hardware_backend == HardwareBackend.VAAPI:
            cmd.extend(self._build_vaapi_command())
        elif self.hardware_backend == HardwareBackend.V4L2M2M:
            cmd.extend(self._build_v4l2m2m_command())
        else:
            # Software encoding
            cmd.extend(self._build_software_command())

        # Add audio (common for all backends)
        cmd.extend(self._build_audio_command())

        # Add output file
        cmd.append(self._temporary_path)

        return cmd

    def _build_qsv_command(self) -> List[str]:
        """Builds QSV-specific FFmpeg command arguments."""
        config = self.transcoding.configuration
        device_path = self.hardware_backend.device_path()

        cmd_parts = []

        # Initialize QSV hardware device
        # Format: qsv=hw:/dev/dri/renderD128 (hw: specifies hardware device)
        cmd_parts.extend(["-init_hw_device", f"qsv=hw:{device_path}"])
        cmd_parts.extend(["-filter_hw_device", "hw"])

        # Input file (no hwaccel before input - use software decoder, QSV encoder)
        cmd_parts.extend(["-i", self.transcoding.original_video.path])

        # Video filter: format conversion and hardware upload (matching working command format)
        # Add vpp_qsv only if scaling or framerate change is needed
        vf_parts = ["format=nv12", "hwupload=extra_hw_frames=64"]
        # Add vpp_qsv for scaling/framerate if needed
        # The QSV filter carries the rate itself rather than taking -r. Omitting
        # `framerate=` leaves the source cadence untouched, which is what a
        # variable-rate source needs.
        # PENDING HARDWARE VERIFICATION (T023): whether vpp_qsv accepts a rational
        # and how it behaves without `framerate=` can only be settled on the NAS.
        qsv_framerate = (
            f"framerate={self._rational(config.video_framerate)}:"
            if config.video_framerate is not None
            else ""
        )
        vf_parts.append(
            f"vpp_qsv={qsv_framerate}h={config.video_height}:"
            f"w=trunc(oh*dar/2)*2,setsar=1"
        )
        vf = ",".join(vf_parts)
        cmd_parts.extend(["-vf", vf])

        # Video encoder
        cmd_parts.extend(["-c:v", self.video_encoder])

        # Profile
        if config.video_profile:
            cmd_parts.extend(["-profile:v", config.video_profile.value])

        # Bitrate
        cmd_parts.extend(["-b:v", f"{config.video_bitrate}k"])
        cmd_parts.extend(["-maxrate", f"{config.video_bitrate}k"])

        # Common flags
        cmd_parts.extend(["-fps_mode", self._fps_mode()])
        cmd_parts.extend(["-sar", "1"])
        cmd_parts.extend(["-movflags", "+faststart"])
        cmd_parts.extend(
            ["-threads", str(self.transcoding.configuration.execution_threads)]
        )

        return cmd_parts

    def _build_vaapi_command(self) -> List[str]:
        """Builds VAAPI-specific FFmpeg command arguments."""
        config = self.transcoding.configuration
        device_path = self.hardware_backend.device_path()

        cmd_parts = []

        cmd_parts.extend(["-vaapi_device", device_path])

        # Hardware acceleration
        cmd_parts.extend(["-hwaccel", "vaapi"])
        cmd_parts.extend(["-hwaccel_device", device_path])
        cmd_parts.extend(["-hwaccel_output_format", "vaapi"])

        # Input file
        cmd_parts.extend(["-i", self.transcoding.original_video.path])

        # Video filter: scale_vaapi
        cmd_parts.extend(["-vf", f"scale_vaapi=w=-2:h={config.video_height}"])

        # Framerate
        cmd_parts.extend(self._framerate_arguments())

        # Video encoder
        cmd_parts.extend(["-c:v", self.video_encoder])

        # Profile
        if config.video_profile:
            cmd_parts.extend(["-profile:v", config.video_profile.value])

        # Bitrate
        cmd_parts.extend(["-b:v", f"{config.video_bitrate}k"])
        cmd_parts.extend(["-maxrate", f"{config.video_bitrate}k"])

        # Common flags
        cmd_parts.extend(["-fps_mode", self._fps_mode()])
        cmd_parts.extend(["-sar", "1"])
        cmd_parts.extend(["-movflags", "+faststart"])
        cmd_parts.extend(
            ["-threads", str(self.transcoding.configuration.execution_threads)]
        )

        return cmd_parts

    def _build_v4l2m2m_command(self) -> List[str]:
        """Builds V4L2M2M-specific FFmpeg command arguments."""
        config = self.transcoding.configuration

        cmd_parts = []

        # V4L2M2M uses hardware decoder in input
        cmd_parts.extend(["-c:v", self.video_encoder])
        cmd_parts.extend(["-i", self.transcoding.original_video.path])

        # Video filter: software scale (no hardware scale available)
        cmd_parts.extend(["-vf", f"scale=w=-2:h={config.video_height}"])

        # Framerate
        cmd_parts.extend(self._framerate_arguments())

        # Video encoder (output) with pixel format
        cmd_parts.extend(["-c:v", self.video_encoder])
        cmd_parts.extend(["-pix_fmt", "nv12"])

        # Bitrate
        cmd_parts.extend(["-b:v", f"{config.video_bitrate}k"])
        cmd_parts.extend(["-maxrate", f"{config.video_bitrate}k"])
        cmd_parts.extend(["-bufsize", f"{config.video_bitrate * 2}k"])

        # Common flags
        cmd_parts.extend(["-fps_mode", self._fps_mode()])
        cmd_parts.extend(["-sar", "1"])

        return cmd_parts

    def _build_software_command(self) -> List[str]:
        """Builds software-only FFmpeg command arguments (no hardware acceleration)."""
        config = self.transcoding.configuration

        cmd_parts = []

        # Input file
        cmd_parts.extend(["-i", self.transcoding.original_video.path])

        # Video filter: software scale
        cmd_parts.extend(["-vf", f"scale=w=-2:h={config.video_height}"])

        # Framerate
        cmd_parts.extend(self._framerate_arguments())

        # Video encoder (software)
        cmd_parts.extend(["-c:v", self.video_encoder])

        # Profile
        if config.video_profile:
            cmd_parts.extend(["-profile:v", config.video_profile.value])

        # Bitrate
        cmd_parts.extend(["-b:v", f"{config.video_bitrate}k"])

        # Common flags
        # This path had no frame-rate mode at all and relied on FFmpeg's default,
        # which leaves passthrough down to inference rather than instruction.
        cmd_parts.extend(["-fps_mode", self._fps_mode()])
        cmd_parts.extend(["-movflags", "+faststart"])

        return cmd_parts

    def _build_audio_command(self) -> List[str]:
        """
        Builds audio encoding command arguments (common for all backends).

        Returns:
            List of audio-related FFmpeg command arguments
        """
        config = self.transcoding.configuration
        cmd_parts = []

        cmd_parts.extend(["-c:a", self.audio_encoder])
        cmd_parts.extend(["-b:a", f"{config.audio_bitrate}k"])

        if config.audio_channels > 0:
            cmd_parts.extend(["-ac", str(config.audio_channels)])

        return cmd_parts
