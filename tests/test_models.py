"""Unit tests for the python_steganographer.models module."""

import pytest
from pydantic import ValidationError

from python_steganographer.models import (
    AlgorithmType,
    ImageConfig,
    PostDecodeRequest,
    PostEncodeRequest,
    SteganographerServerConfig,
)


# Steganographer Server Configuration Models
class TestSteganographerServerConfig:
    """Unit tests for the SteganographerServerConfig class."""

    def test_model_dump(
        self,
        mock_image_config: ImageConfig,
        mock_steganographer_server_config: SteganographerServerConfig,
    ) -> None:
        """Test the model_dump method."""
        config_dict = mock_steganographer_server_config.model_dump()
        assert config_dict["image"] == mock_image_config.model_dump()

    def test_old_encryption_settings_are_ignored(self) -> None:
        """Test that a config file from before PINs, with RSA settings, still loads."""
        config = SteganographerServerConfig.model_validate(
            {"encryption": {"private_key_size": 2048, "iv_size": 16, "aes_key_size": 32}}
        )
        assert "encryption" not in config.model_dump()


# API Request Models
class TestRequests:
    """Unit tests for the request models."""

    def test_encode_request_needs_pin(self) -> None:
        """Test that a message can't be encoded without a PIN."""
        with pytest.raises(ValidationError, match="pin"):
            PostEncodeRequest(image_data="", output_format="png", message="Hi", pin="", algorithm=AlgorithmType.LSB)

    def test_encode_request_needs_message(self) -> None:
        """Test that an empty message can't be encoded."""
        with pytest.raises(ValidationError, match="message"):
            PostEncodeRequest(image_data="", output_format="png", message="", pin="1234", algorithm=AlgorithmType.LSB)

    def test_decode_request_needs_pin(self) -> None:
        """Test that an image can't be decoded without a PIN."""
        with pytest.raises(ValidationError, match="pin"):
            PostDecodeRequest(image_data="", pin="", algorithm=AlgorithmType.LSB)
