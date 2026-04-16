from pathlib import Path


class Settings:
    """Static configuration for local development."""

    def __init__(self) -> None:
        app_dir = Path(__file__).resolve().parent.parent
        backend_dir = app_dir.parent
        project_root = backend_dir.parent

        self.project_root = project_root
        self.backend_dir = backend_dir
        self.frontend_dir = project_root / "frontend"
        self.storage_root = backend_dir / "storage"
        self.upload_dir = self.storage_root / "uploads"
        self.processed_dir = self.storage_root / "processed"
        self.mask_dir = self.storage_root / "masks"
        self.metadata_dir = self.storage_root / "metadata"
        self.max_clusters = 10
        self.default_clusters = 5

    def ensure_directories(self) -> None:
        """Create required local directories."""
        for path in (
            self.storage_root,
            self.upload_dir,
            self.processed_dir,
            self.mask_dir,
            self.metadata_dir,
            self.frontend_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
