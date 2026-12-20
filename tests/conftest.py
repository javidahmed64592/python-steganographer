"""Pytest fixtures for the application's unit tests."""

import base64
import io
from collections.abc import Callable, Generator
from importlib.metadata import PackageMetadata
from unittest.mock import MagicMock, patch

import imageio.v3 as iio
import numpy as np
import pytest
from fastapi.testclient import TestClient
from numpy.typing import NDArray
from python_template_server.models import RateLimitConfigModel
from slowapi import Limiter

from python_steganographer.algorithm import DCTAlgorithm, LSBAlgorithm
from python_steganographer.image import Image
from python_steganographer.models import (
    AlgorithmType,
    ImageConfig,
    PostCapacityRequest,
    PostDecodeRequest,
    PostEncodeRequest,
    SteganographerServerConfig,
)
from python_steganographer.routers import ImageRouter
from python_steganographer.server import IMAGE_ROUTER, SteganographerServer

rng = np.random.default_rng(42)

MOCK_PIN = "1234"


# Steganographer Server Configuration fixtures
@pytest.fixture
def mock_image_config() -> ImageConfig:
    """Provide a mock ImageConfig instance."""
    return ImageConfig(dct_block_size=8, dct_coefficient=3, dct_quantization_factor=10)


@pytest.fixture
def mock_steganographer_server_config(mock_image_config: ImageConfig) -> SteganographerServerConfig:
    """Provide a mock SteganographerServerConfig instance."""
    return SteganographerServerConfig(image=mock_image_config)


# API Request fixtures
@pytest.fixture
def mock_post_encode_request(mock_big_image_bytes: bytes) -> PostEncodeRequest:
    """Provide a mock PostEncodeRequest instance."""
    image_data = base64.b64encode(mock_big_image_bytes).decode("utf-8")
    return PostEncodeRequest(
        image_data=image_data,
        output_format="png",
        message="Test message",
        pin=MOCK_PIN,
        algorithm=AlgorithmType.LSB,
    )


@pytest.fixture
def mock_post_decode_request(mock_big_image_bytes: bytes) -> PostDecodeRequest:
    """Provide a mock PostDecodeRequest instance."""
    image_data = base64.b64encode(mock_big_image_bytes).decode("utf-8")
    return PostDecodeRequest(
        image_data=image_data,
        pin=MOCK_PIN,
        algorithm=AlgorithmType.LSB,
    )


@pytest.fixture
def mock_post_capacity_request(mock_big_image_bytes: bytes) -> PostCapacityRequest:
    """Provide a mock PostCapacityRequest instance."""
    image_data = base64.b64encode(mock_big_image_bytes).decode("utf-8")
    return PostCapacityRequest(
        image_data=image_data,
        algorithm=AlgorithmType.LSB,
    )


# Algorithm fixtures
@pytest.fixture
def lsb_algorithm() -> LSBAlgorithm:
    """Create LSB algorithm instance."""
    return LSBAlgorithm()


@pytest.fixture
def dct_algorithm(mock_image_config: ImageConfig) -> DCTAlgorithm:
    """Create DCT algorithm instance."""
    return DCTAlgorithm(
        block_size=mock_image_config.dct_block_size,
        dct_coefficient=mock_image_config.dct_coefficient,
        quantization_factor=mock_image_config.dct_quantization_factor,
    )


# Image fixtures
@pytest.fixture
def mock_image() -> NDArray[np.uint8]:
    """Create a sample 64x64x3 image for testing."""
    return rng.integers(0, 256, size=(64, 64, 3), dtype=np.uint8)


@pytest.fixture
def mock_big_image() -> NDArray[np.uint8]:
    """Create a sample 640x640x3 image for testing."""
    return rng.integers(0, 256, size=(640, 640, 3), dtype=np.uint8)


@pytest.fixture
def mock_image_channel(mock_image: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Create a sample 64x64 image channel for testing."""
    return mock_image[:, :, 0]


@pytest.fixture
def mock_load_image(mock_big_image: NDArray[np.uint8]) -> Generator[MagicMock]:
    """Fixture to mock image loading from file."""
    with patch("python_steganographer.image.skimage.io.imread", return_value=mock_big_image) as mock_imread:
        yield mock_imread


@pytest.fixture
def mock_big_image_bytes(mock_big_image: NDArray[np.uint8]) -> bytes:
    """Provide bytes of a mock big image."""
    return mock_big_image.tobytes()


@pytest.fixture
def mock_image_instance_lsb(mock_load_image: MagicMock, mock_big_image_bytes: bytes) -> Image:
    """Create an Image instance with LSB algorithm."""
    mock_image_instance = Image.lsb()
    mock_image_instance.load_image(image_bytes=mock_big_image_bytes)
    return mock_image_instance


@pytest.fixture
def mock_image_instance_dct(mock_load_image: MagicMock, mock_big_image_bytes: bytes) -> Image:
    """Create an Image instance with DCT algorithm."""
    mock_image_instance = Image.dct(block_size=8, dct_coefficient=3, quantization_factor=10)
    mock_image_instance.load_image(image_bytes=mock_big_image_bytes)
    return mock_image_instance


# Server fixtures
@pytest.fixture(autouse=True)
def mock_limiter() -> Limiter:
    """Provide a mock Limiter instance for testing."""
    mock_limiter = MagicMock(spec=Limiter)
    mock_limiter.limit.return_value = MagicMock(return_value=MagicMock())
    return mock_limiter


@pytest.fixture
def mock_image_router(mock_limiter: Limiter, mock_image_config: ImageConfig) -> ImageRouter:
    """Provide an ImageRouter instance for testing."""
    IMAGE_ROUTER.configure(
        limiter=mock_limiter,
        rate_limit="10/minute",
    )
    IMAGE_ROUTER.setup_routes()
    IMAGE_ROUTER.configure_router(image_config=mock_image_config)
    return IMAGE_ROUTER


# End-to-end fixtures
type ToImageBytes = Callable[[NDArray[np.uint8]], bytes]


@pytest.fixture
def to_image_bytes() -> ToImageBytes:
    """Provide a function that saves an image array as a PNG file."""

    def save(array: NDArray[np.uint8]) -> bytes:
        buffer = io.BytesIO()
        iio.imwrite(buffer, array, extension=".png")
        return buffer.getvalue()

    return save


@pytest.fixture
def mock_package_metadata() -> Generator[MagicMock]:
    """Mock importlib.metadata.metadata to return a mock PackageMetadata."""
    with patch("python_template_server.template_server.metadata") as mock_metadata:
        mock_pkg_metadata = MagicMock(spec=PackageMetadata)
        metadata_dict = {
            "Name": "python-steganographer",
            "Version": "0.1.0",
            "Summary": "A FastAPI application for steganography.",
        }
        mock_pkg_metadata.__getitem__.side_effect = lambda key: metadata_dict[key]
        mock_metadata.return_value = mock_pkg_metadata
        yield mock_metadata


@pytest.fixture
def client(mock_package_metadata: MagicMock, mock_image_config: ImageConfig) -> Generator[TestClient]:
    """Provide a client for a running server, with its real routes and no rate limit.

    The server gets a new ImageRouter, because IMAGE_ROUTER keeps the routes that other tests add to it.
    """
    config = SteganographerServerConfig(image=mock_image_config, rate_limit=RateLimitConfigModel(enabled=False))
    with (
        patch("python_steganographer.server.SteganographerServerConfig.save_to_file"),
        patch("python_steganographer.server.IMAGE_ROUTER", ImageRouter(prefix="/image")),
    ):
        server = SteganographerServer(config=config)
    with TestClient(server.app, base_url="http://localhost:8000") as client:
        yield client
