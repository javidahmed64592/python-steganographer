"""Unit tests for the python_steganographer.image module."""

from collections.abc import Callable
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from numpy.typing import NDArray

from python_steganographer.errors import SteganographyError
from python_steganographer.image import Image

MOCK_MSG = "Test"
MOCK_PIN = "1234"

type ToImageBytes = Callable[[NDArray[np.uint8]], bytes]


@pytest.fixture(params=["lsb", "dct"])
def image_instance(
    request: pytest.FixtureRequest, mock_image_instance_lsb: Image, mock_image_instance_dct: Image
) -> Image:
    """Provide an Image instance with each algorithm.

    :param pytest.FixtureRequest request: Which algorithm to use
    """
    return mock_image_instance_lsb if request.param == "lsb" else mock_image_instance_dct


def make_image(algorithm: str) -> Image:
    """Make an Image instance without loading an image.

    :param str algorithm: "lsb" or "dct"
    :return Image: Image instance with that algorithm
    """
    return Image.lsb() if algorithm == "lsb" else Image.dct(block_size=8, dct_coefficient=3, quantization_factor=10)


class TestImage:
    """Unit tests for the Image class."""

    def test_encode_and_decode_channel(self, image_instance: Image) -> None:
        """Test encoding and decoding a message in an image channel."""
        for channel in [0, 1, 2]:
            image_instance.encode_channel(channel=channel, msg=MOCK_MSG)
            assert image_instance.decode_channel(channel=channel) == MOCK_MSG

    def test_encode_and_decode(self, image_instance: Image) -> None:
        """Test encoding and decoding a message in an image."""
        image_instance.encode(msg=MOCK_MSG, pin=MOCK_PIN)
        assert image_instance.decode(pin=MOCK_PIN) == MOCK_MSG

    def test_encode_uses_all_channels(self, image_instance: Image) -> None:
        """Test that the encrypted message is split across the red, green and blue channels."""
        image_instance.encode(msg=MOCK_MSG, pin=MOCK_PIN)
        parts = [image_instance.decode_channel(channel) for channel in range(3)]
        # The first channels hold equal parts, and the last holds the rest
        assert all(parts)
        assert len(parts[0]) == len(parts[1]) >= len(parts[2])
        assert len(parts[0]) - len(parts[2]) < 3  # noqa: PLR2004

    def test_decode_wrong_pin(self, image_instance: Image) -> None:
        """Test that a wrong PIN is refused."""
        image_instance.encode(msg=MOCK_MSG, pin=MOCK_PIN)
        with pytest.raises(SteganographyError, match="No message found with this PIN"):
            image_instance.decode(pin="4321")

    def test_decode_image_without_message(self, image_instance: Image) -> None:
        """Test that an image with no message is refused, whatever its pixels hold."""
        with pytest.raises(SteganographyError, match="No message found with this PIN"):
            image_instance.decode(pin=MOCK_PIN)

    def test_decode_payload_not_base64(self, image_instance: Image) -> None:
        """Test that a channel holding text that isn't base64 is refused."""
        for channel in range(3):
            image_instance.encode_channel(channel, "a")
        with pytest.raises(SteganographyError, match="No message found with this PIN"):
            image_instance.decode(pin=MOCK_PIN)

    def test_get_capacity_is_exact(self, image_instance: Image) -> None:
        """Test that a message as long as the capacity fits, and a longer one is refused."""
        capacity = image_instance.get_capacity()
        assert capacity > 0

        original = image_instance.array.copy()
        image_instance.encode(msg="a" * capacity, pin=MOCK_PIN)
        assert image_instance.decode(pin=MOCK_PIN) == "a" * capacity

        image_instance.array = original
        with pytest.raises(SteganographyError, match=f"can hold {capacity} characters"):
            image_instance.encode(msg="a" * (capacity + 1), pin=MOCK_PIN)

    def test_get_capacity_too_small(self) -> None:
        """Test that an image too small for the encryption's overhead has no capacity."""
        image = Image.dct(block_size=8, dct_coefficient=3, quantization_factor=10)
        image.array = np.zeros((16, 16, 3), dtype=np.uint8)
        assert image.get_capacity() == 0


class TestLoadImage:
    """Unit tests for loading images."""

    def test_load_grayscale_image(self, to_image_bytes: ToImageBytes) -> None:
        """Test that an image without colour channels is refused."""
        image = Image.lsb()
        with pytest.raises(SteganographyError, match="Use a colour image"):
            image.load_image(to_image_bytes(np.zeros((32, 32), dtype=np.uint8)))

    def test_load_image_with_alpha(self, to_image_bytes: ToImageBytes) -> None:
        """Test that an image with an alpha channel loads, and keeps its alpha channel."""
        image = Image.lsb()
        image.load_image(to_image_bytes(np.zeros((32, 32, 4), dtype=np.uint8)))
        assert image.array.shape == (32, 32, 4)


class TestEncodeToBytes:
    """Unit tests for encoding and checking the saved image."""

    @pytest.fixture
    def png_bytes(self, to_image_bytes: ToImageBytes) -> bytes:
        """Provide a PNG with noise, pure black and pure white areas."""
        array = np.random.default_rng(7).integers(0, 256, size=(256, 256, 3), dtype=np.uint8)
        array[:64] = 0
        array[64:128] = 255
        return to_image_bytes(array)

    @pytest.mark.parametrize("algorithm", ["lsb", "dct"])
    def test_encode_to_png(self, algorithm: str, png_bytes: bytes) -> None:
        """Test that the saved PNG decodes to the message.

        :param str algorithm: "lsb" or "dct"
        """
        image = make_image(algorithm)
        image.load_image(png_bytes)
        encoded = image.encode_to_bytes(msg=MOCK_MSG, pin=MOCK_PIN, format_str="png")

        decoder = make_image(algorithm)
        decoder.load_image(encoded)
        assert decoder.decode(pin=MOCK_PIN) == MOCK_MSG

    @pytest.mark.parametrize("algorithm", ["lsb", "dct"])
    def test_encode_to_jpeg_is_refused(self, algorithm: str, png_bytes: bytes) -> None:
        """Test that a format that loses the message is refused instead of returned.

        :param str algorithm: "lsb" or "dct"
        """
        image = make_image(algorithm)
        image.load_image(png_bytes)
        with pytest.raises(SteganographyError, match="couldn't be read back from the encoded JPG image"):
            image.encode_to_bytes(msg=MOCK_MSG, pin=MOCK_PIN, format_str="jpg")

    def test_encode_to_bytes_message_changed(self, png_bytes: bytes) -> None:
        """Test that a saved image that decodes to a different message is refused."""
        image = Image.lsb()
        image.load_image(png_bytes)
        with (
            patch.object(Image, "decode", return_value="Different"),
            pytest.raises(SteganographyError, match="couldn't be read back"),
        ):
            image.encode_to_bytes(msg=MOCK_MSG, pin=MOCK_PIN, format_str="png")

    def test_encode_to_bytes_too_long(self, mock_load_image: MagicMock, mock_big_image: NDArray[np.uint8]) -> None:
        """Test that a message that doesn't fit is refused before anything is saved."""
        image = Image.lsb()
        image.load_image(b"")
        with (
            patch.object(Image, "save_image_to_bytes") as mock_save,
            pytest.raises(SteganographyError, match="too long for this image"),
        ):
            image.encode_to_bytes(msg="a" * (image.get_capacity() + 1), pin=MOCK_PIN, format_str="png")
        mock_save.assert_not_called()
