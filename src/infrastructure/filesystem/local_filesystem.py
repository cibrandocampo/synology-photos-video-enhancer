"""Local filesystem implementation."""
import os
from typing import List, Optional
from pathlib import Path

from domain.ports.filesystem import Filesystem


class LocalFilesystem(Filesystem):
    """Local filesystem implementation."""
    
    def __init__(self, video_extensions: List[str]):
        """
        Initializes the filesystem.
        
        Args:
            video_extensions: List of video file extensions to search for
        """
        self.video_extensions = video_extensions
    
    def find_videos(self, directory: str) -> List[str]:
        """Finds all video files in a directory and subdirectories."""
        if not os.path.isdir(directory):
            return []
        
        suffixes = tuple(f'.{extension}' for extension in self.video_extensions)
        video_files = []
        for root, directories, files in os.walk(directory, followlinks=True):
            # Pruned in place so Synology's directories are never entered: @eaDir
            # holds one folder per photo and video, most of the tree.
            directories[:] = [name for name in directories if self._is_searchable(name)]
            video_files.extend(
                os.path.join(root, name)
                for name in files
                if name.endswith(suffixes) and self._is_searchable(name)
            )
        
        return sorted(video_files)

    @staticmethod
    def _is_searchable(name: str) -> bool:
        """Rejects hidden entries and Synology's @eaDir and #recycle directories."""
        return not name.startswith('.') and '@eaDir' not in name and '#recycle' not in name
    
    def file_exists(self, path: str) -> bool:
        """Checks if a file exists."""
        return os.path.isfile(path)

    def read_file(self, path: str) -> Optional[str]:
        """Reads file contents, returns None if file does not exist."""
        if not os.path.isfile(path):
            return None
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()

    def ensure_directory(self, path: str) -> None:
        """Ensures directory exists, creating parents if needed."""
        os.makedirs(path, exist_ok=True)
    
    def find_transcoded_video(self, original_video_path: str) -> str:
        """Finds the transcoded video file associated with an original video."""
        video_file = Path(original_video_path)
        ea_dir = video_file.parent / '@eaDir' / video_file.name
        
        if not ea_dir.exists():
            return ""
        
        # Look for common Synology transcoded files
        transcoded_names = ['SYNOPHOTO_FILM_M.mp4', 'SYNOPHOTO_FILM_H.mp4']
        
        for name in transcoded_names:
            transcoded_path = ea_dir / name
            if transcoded_path.exists():
                return str(transcoded_path)
        
        return ""
