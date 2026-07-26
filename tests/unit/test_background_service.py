import pytest
from unittest.mock import patch, MagicMock
from backend.services.background_service import BackgroundService
from backend.api.models.background import BackgroundCreate

@pytest.mark.asyncio
async def test_list_backgrounds():
    service = BackgroundService()
    with patch.object(service, '_load_backgrounds_raw', return_value={
        "minecraft": ["url", "file.mp4", "citation", "center"]
    }):
        backgrounds = await service.list_backgrounds()
        assert len(backgrounds) == 1
        assert backgrounds[0].key == "minecraft"
        assert backgrounds[0].filename == "file.mp4"

@pytest.mark.asyncio
async def test_create_background():
    service = BackgroundService()
    bg_in = BackgroundCreate(
        key="test_bg",
        youtube_url="https://youtube.com/watch?v=123",
        filename="test.mp4",
        citation="Test"
    )
    with patch.object(service, '_load_backgrounds_raw', return_value={}):
        with patch.object(service, '_save_backgrounds_raw') as mock_save:
            bg = await service.create_background(bg_in)
            assert bg.key == "test_bg"
            mock_save.assert_called_once()
            raw_data = mock_save.call_args[0][0]
            assert "test_bg" in raw_data
            assert raw_data["test_bg"]["url"] == "https://youtube.com/watch?v=123"
