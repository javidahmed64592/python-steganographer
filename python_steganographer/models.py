"""Pydantic models for the server."""

from enum import StrEnum, auto

from pydantic import BaseModel, Field
from python_template_server.models import BaseResponse, TemplateServerConfig


# Steganographer Server Configuration Models
class ImageConfig(BaseModel):
    """Configuration model for image settings."""

    dct_block_size: int = Field(default=8, description="DCT block size", ge=4)
    dct_coefficient: int = Field(
        default=3, description="DCT coefficient to modify (1-indexed, avoid DC component)", ge=1
    )
    dct_quantization_factor: int = Field(default=10, description="Quantization factor for DCT coefficients", ge=1)


class SteganographerServerConfig(TemplateServerConfig):
    """Configuration model for the Steganographer Server."""

    image: ImageConfig = Field(default_factory=ImageConfig, description="Image processing configuration")


# Steganography Models
class AlgorithmType(StrEnum):
    """Enumeration of supported steganography algorithms."""

    LSB = auto()
    DCT = auto()


# API Response Models
class PostEncodeResponse(BaseResponse):
    """Response model for encoding data into an image."""

    image_data: str = Field(..., description="Base64-encoded image bytes")


class PostDecodeResponse(BaseResponse):
    """Response model for decoding data from an image."""

    decoded_message: str = Field(..., description="The decoded message from the image")


class PostCapacityResponse(BaseResponse):
    """Response model for checking image capacity for steganography."""

    capacity_characters: int = Field(
        ..., description="The longest message that the image can hold, in UTF-8 bytes (one per ASCII character)"
    )


# API Request Models
class PostEncodeRequest(BaseModel):
    """Request model for encoding data into an image."""

    image_data: str = Field(..., description="Base64-encoded image bytes")
    output_format: str = Field(..., description="Output image format")
    message: str = Field(..., description="The message to encode", min_length=1)
    pin: str = Field(..., description="The PIN that is needed to decode the message", min_length=1)
    algorithm: AlgorithmType = Field(..., description="The steganography algorithm to use")


class PostDecodeRequest(BaseModel):
    """Request model for decoding data from an image."""

    image_data: str = Field(..., description="Base64-encoded image bytes")
    pin: str = Field(..., description="The PIN that the message was encoded with", min_length=1)
    algorithm: AlgorithmType = Field(..., description="The steganography algorithm to use")


class PostCapacityRequest(BaseModel):
    """Request model for checking image capacity for steganography."""

    image_data: str = Field(..., description="Base64-encoded image bytes")
    algorithm: AlgorithmType = Field(..., description="The steganography algorithm to use")
