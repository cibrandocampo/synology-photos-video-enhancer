"""Tests for local filesystem."""
import pytest
import os
from pathlib import Path
from unittest.mock import patch
from infrastructure.filesystem.local_filesystem import LocalFilesystem


class TestLocalFilesystem:
    """Tests for LocalFilesystem."""
    
    @pytest.fixture
    def filesystem(self):
        """Creates a LocalFilesystem instance."""
        return LocalFilesystem(["mp4", "avi", "mkv"])
    
    def test_init_sets_video_extensions(self, filesystem):
        """Test that __init__ sets video extensions."""
        assert filesystem.video_extensions == ["mp4", "avi", "mkv"]
    
    def test_find_videos_empty_directory(self, filesystem, temp_dir):
        """Test find_videos returns empty list for empty directory."""
        videos = filesystem.find_videos(temp_dir)
        assert videos == []
    
    def test_find_videos_nonexistent_directory(self, filesystem):
        """Test find_videos returns empty list for nonexistent directory."""
        videos = filesystem.find_videos("/nonexistent/path")
        assert videos == []
    
    def test_find_videos_with_files(self, filesystem, temp_dir):
        """Test find_videos finds video files."""
        # Create test video files
        video1 = os.path.join(temp_dir, "video1.mp4")
        video2 = os.path.join(temp_dir, "video2.avi")
        non_video = os.path.join(temp_dir, "document.txt")
        
        Path(video1).touch()
        Path(video2).touch()
        Path(non_video).touch()
        
        videos = filesystem.find_videos(temp_dir)
        
        assert len(videos) == 2
        assert video1 in videos
        assert video2 in videos
        assert non_video not in videos
    
    def test_find_videos_filters_eadir(self, filesystem, temp_dir):
        """Test find_videos filters out @eaDir directories."""
        # Create video in @eaDir
        eadir = os.path.join(temp_dir, "@eaDir", "video.mp4")
        Path(eadir).parent.mkdir(parents=True, exist_ok=True)
        Path(eadir).touch()
        
        # Create normal video
        normal_video = os.path.join(temp_dir, "normal.mp4")
        Path(normal_video).touch()
        
        videos = filesystem.find_videos(temp_dir)
        
        assert normal_video in videos
        assert eadir not in videos
    
    def test_find_videos_filters_recycle(self, filesystem, temp_dir):
        """Test find_videos filters out #recycle directories."""
        # Create video in #recycle
        recycle = os.path.join(temp_dir, "#recycle", "video.mp4")
        Path(recycle).parent.mkdir(parents=True, exist_ok=True)
        Path(recycle).touch()
        
        videos = filesystem.find_videos(temp_dir)
        
        assert recycle not in videos
    
    def test_file_exists_true(self, filesystem, temp_dir):
        """Test file_exists returns True for existing file."""
        test_file = os.path.join(temp_dir, "test.mp4")
        Path(test_file).touch()
        
        assert filesystem.file_exists(test_file) is True
    
    def test_file_exists_false(self, filesystem, temp_dir):
        """Test file_exists returns False for nonexistent file."""
        test_file = os.path.join(temp_dir, "nonexistent.mp4")
        
        assert filesystem.file_exists(test_file) is False
    
    def test_find_transcoded_video_not_exists(self, filesystem, temp_dir):
        """Test find_transcoded_video returns empty string when @eaDir doesn't exist."""
        video_path = os.path.join(temp_dir, "video.mp4")
        Path(video_path).touch()
        
        result = filesystem.find_transcoded_video(video_path)
        
        assert result == ""
    
    def test_find_transcoded_video_exists(self, filesystem, temp_dir):
        """Test find_transcoded_video finds transcoded video."""
        video_path = os.path.join(temp_dir, "video.mp4")
        Path(video_path).touch()
        
        # Create @eaDir structure
        ea_dir = Path(temp_dir) / '@eaDir' / 'video.mp4'
        ea_dir.mkdir(parents=True, exist_ok=True)
        transcoded = ea_dir / "SYNOPHOTO_FILM_H.mp4"
        transcoded.touch()
        
        result = filesystem.find_transcoded_video(video_path)
        
        assert result == str(transcoded)
    
    def test_find_transcoded_video_finds_m(self, filesystem, temp_dir):
        """Test find_transcoded_video finds SYNOPHOTO_FILM_M."""
        video_path = os.path.join(temp_dir, "video.mp4")
        Path(video_path).touch()
        
        # Create @eaDir structure with M file
        ea_dir = Path(temp_dir) / '@eaDir' / 'video.mp4'
        ea_dir.mkdir(parents=True, exist_ok=True)
        transcoded_m = ea_dir / "SYNOPHOTO_FILM_M.mp4"
        transcoded_m.touch()
        
        result = filesystem.find_transcoded_video(video_path)
        
        # Should return M (checked first in the list)
        assert result == str(transcoded_m)
    
    def test_read_file_existing_file(self, filesystem, temp_dir):
        """Test read_file returns contents of existing file."""
        test_file = os.path.join(temp_dir, "test.txt")
        Path(test_file).write_text("hello world", encoding="utf-8")

        result = filesystem.read_file(test_file)

        assert result == "hello world"

    def test_read_file_nonexistent_file(self, filesystem):
        """Test read_file returns None for nonexistent file."""
        result = filesystem.read_file("/nonexistent/file.txt")

        assert result is None

    def test_read_file_returns_none_for_directory(self, filesystem, temp_dir):
        """Test read_file returns None when path points to a directory (not a file)."""
        result = filesystem.read_file(temp_dir)

        assert result is None

    def test_read_file_propagates_unicode_decode_error(self, filesystem, temp_dir):
        """Test read_file propagates UnicodeDecodeError instead of swallowing it."""
        binary_file = os.path.join(temp_dir, "binary.bin")
        Path(binary_file).write_bytes(b"\xff\xfe\xfd\x00\x80")

        with pytest.raises(UnicodeDecodeError):
            filesystem.read_file(binary_file)

    def test_ensure_directory_creates_directory(self, filesystem, temp_dir):
        """Test ensure_directory creates a new directory."""
        new_dir = os.path.join(temp_dir, "new", "nested", "dir")

        filesystem.ensure_directory(new_dir)

        assert os.path.isdir(new_dir)

    def test_ensure_directory_existing_directory(self, filesystem, temp_dir):
        """Test ensure_directory does not fail if directory already exists."""
        filesystem.ensure_directory(temp_dir)

        assert os.path.isdir(temp_dir)

    def test_find_videos_recursive(self, filesystem, temp_dir):
        """Test find_videos searches recursively."""
        # Create nested directory structure
        subdir = os.path.join(temp_dir, "subdir", "nested")
        os.makedirs(subdir, exist_ok=True)
        
        video1 = os.path.join(temp_dir, "video1.mp4")
        video2 = os.path.join(subdir, "video2.avi")
        
        Path(video1).touch()
        Path(video2).touch()
        
        videos = filesystem.find_videos(temp_dir)
        
        assert len(videos) == 2
        assert video1 in videos
        assert video2 in videos

    def test_find_videos_never_enters_eadir(self, filesystem, temp_dir):
        """Most of a Synology library lives there; walking it is what made scans slow."""
        os.makedirs(os.path.join(temp_dir, "album", "@eaDir", "video.mp4"))

        with patch("os.scandir", wraps=os.scandir) as scandir:
            filesystem.find_videos(temp_dir)

        assert [call.args[0] for call in scandir.call_args_list] == [
            temp_dir,
            os.path.join(temp_dir, "album"),
        ]

    def test_find_videos_follows_linked_directories(self, filesystem, temp_dir):
        library = Path(temp_dir, "library")
        elsewhere = Path(temp_dir, "elsewhere")
        library.mkdir()
        elsewhere.mkdir()
        (elsewhere / "video.mp4").touch()
        (library / "linked").symlink_to(elsewhere)

        assert filesystem.find_videos(str(library)) == [
            str(library / "linked" / "video.mp4")
        ]

    def test_find_videos_ignores_hidden_files(self, filesystem, temp_dir):
        Path(temp_dir, "._video.mp4").touch()

        assert filesystem.find_videos(temp_dir) == []
