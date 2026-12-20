"""End-to-end tests: images go through the running server's API and are read back.

These use real PNG files and no mocks, so they catch anything that loses the message on the way, from
the algorithms to the file format.
"""

import base64
from collections.abc import Callable

import imageio.v3 as iio
import numpy as np
import pytest
from fastapi.testclient import TestClient
from numpy.typing import NDArray

from python_steganographer.models import AlgorithmType

MOCK_MSG = "Meet at the old bridge at 9pm. Bring the map 🗺️"
MOCK_PIN = "2468"

type ToImageBytes = Callable[[NDArray[np.uint8]], bytes]

rng = np.random.default_rng(11)


def photo_like(height: int, width: int) -> NDArray[np.uint8]:
    """Make an image with noise, smooth gradients, and pure black and white areas.

    :param int height: Height in pixels
    :param int width: Width in pixels
    :return NDArray[np.uint8]: RGB image array
    """
    array = rng.integers(0, 256, size=(height, width, 3), dtype=np.uint8)
    array[: height // 4] = 0
    array[height // 4 : height // 2] = 255
    gradient = np.linspace(0, 255, width).astype(np.uint8)
    array[height // 2 : 3 * height // 4] = gradient[np.newaxis, :, np.newaxis]
    return array


def b64(data: bytes) -> str:
    """Encode bytes as base64 text, as the page sends them.

    :param bytes data: Bytes to encode
    :return str: Base64 text
    """
    return base64.b64encode(data).decode("utf-8")


def encode(
    client: TestClient,
    image_bytes: bytes,
    algorithm: AlgorithmType,
    *,
    message: str = MOCK_MSG,
    pin: str = MOCK_PIN,
    output_format: str = "png",
) -> dict:
    """Send an encode request and return the response's JSON.

    :param TestClient client: Client for the running server
    :param bytes image_bytes: The image file
    :param AlgorithmType algorithm: The algorithm to use
    :param str message: The message to hide
    :param str pin: The PIN to encrypt it with
    :param str output_format: The format to save the result in
    :return dict: Response JSON, with the status code under "status_code"
    """
    response = client.post(
        "/api/image/encode",
        json={
            "image_data": b64(image_bytes),
            "output_format": output_format,
            "message": message,
            "pin": pin,
            "algorithm": algorithm,
        },
    )
    return response.json() | {"status_code": response.status_code}


def decode(client: TestClient, image_data: str, algorithm: AlgorithmType, *, pin: str = MOCK_PIN) -> dict:
    """Send a decode request and return the response's JSON.

    :param TestClient client: Client for the running server
    :param str image_data: The image file, as base64 text
    :param AlgorithmType algorithm: The algorithm to use
    :param str pin: The PIN to decrypt with
    :return dict: Response JSON, with the status code under "status_code"
    """
    response = client.post("/api/image/decode", json={"image_data": image_data, "pin": pin, "algorithm": algorithm})
    return response.json() | {"status_code": response.status_code}


def capacity(client: TestClient, image_bytes: bytes, algorithm: AlgorithmType) -> int:
    """Ask the server how long a message the image can hold.

    :param TestClient client: Client for the running server
    :param bytes image_bytes: The image file
    :param AlgorithmType algorithm: The algorithm to use
    :return int: The capacity
    """
    response = client.post("/api/image/capacity", json={"image_data": b64(image_bytes), "algorithm": algorithm})
    assert response.status_code == 200  # noqa: PLR2004
    return int(response.json()["capacity_characters"])


@pytest.mark.parametrize("algorithm", list(AlgorithmType))
class TestEndToEnd:
    """Encode through the API, then decode the image that came back."""

    def test_encode_then_decode(
        self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType
    ) -> None:
        """Test that a message comes back with the right PIN.

        :param AlgorithmType algorithm: The algorithm to use
        """
        encoded = encode(client, to_image_bytes(photo_like(256, 256)), algorithm)
        assert encoded["status_code"] == 200  # noqa: PLR2004

        decoded = decode(client, encoded["image_data"], algorithm)
        assert decoded["status_code"] == 200  # noqa: PLR2004
        assert decoded["decoded_message"] == MOCK_MSG

    def test_wrong_pin(self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType) -> None:
        """Test that a wrong PIN gets a clear error, not the message or a server error.

        :param AlgorithmType algorithm: The algorithm to use
        """
        encoded = encode(client, to_image_bytes(photo_like(256, 256)), algorithm)

        decoded = decode(client, encoded["image_data"], algorithm, pin="1357")
        assert decoded["status_code"] == 400  # noqa: PLR2004
        assert decoded["detail"] == "No message found with this PIN and algorithm"

    def test_wrong_algorithm(self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType) -> None:
        """Test that decoding with the other algorithm gets a clear error.

        :param AlgorithmType algorithm: The algorithm to encode with
        """
        other = AlgorithmType.DCT if algorithm == AlgorithmType.LSB else AlgorithmType.LSB
        encoded = encode(client, to_image_bytes(photo_like(256, 256)), algorithm)

        decoded = decode(client, encoded["image_data"], other)
        assert decoded["status_code"] == 400  # noqa: PLR2004

    def test_image_without_message(
        self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType
    ) -> None:
        """Test that an image with no message gets a clear error.

        :param AlgorithmType algorithm: The algorithm to use
        """
        decoded = decode(client, b64(to_image_bytes(photo_like(256, 256))), algorithm)
        assert decoded["status_code"] == 400  # noqa: PLR2004

    def test_message_at_capacity(
        self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType
    ) -> None:
        """Test that a message as long as the capacity comes back, and a longer one is refused.

        :param AlgorithmType algorithm: The algorithm to use
        """
        image_bytes = to_image_bytes(photo_like(128, 128))
        longest = capacity(client, image_bytes, algorithm)
        assert longest > 0

        encoded = encode(client, image_bytes, algorithm, message="x" * longest)
        assert encoded["status_code"] == 200  # noqa: PLR2004
        assert decode(client, encoded["image_data"], algorithm)["decoded_message"] == "x" * longest

        too_long = encode(client, image_bytes, algorithm, message="x" * (longest + 1))
        assert too_long["status_code"] == 400  # noqa: PLR2004
        assert "too long" in too_long["detail"]

    def test_jpeg_is_refused(self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType) -> None:
        """Test that the server refuses to return a JPEG, which would lose the message.

        :param AlgorithmType algorithm: The algorithm to use
        """
        encoded = encode(client, to_image_bytes(photo_like(256, 256)), algorithm, output_format="jpeg")
        assert encoded["status_code"] == 400  # noqa: PLR2004
        assert "couldn't be read back" in encoded["detail"]
        assert "image_data" not in encoded

    def test_image_with_alpha(self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType) -> None:
        """Test that a PNG with transparency works, and stays transparent.

        :param AlgorithmType algorithm: The algorithm to use
        """
        array = np.dstack([photo_like(256, 256), np.full((256, 256), 200, dtype=np.uint8)])
        encoded = encode(client, to_image_bytes(array), algorithm)
        assert encoded["status_code"] == 200  # noqa: PLR2004
        assert decode(client, encoded["image_data"], algorithm)["decoded_message"] == MOCK_MSG

        decoded_array = iio.imread(base64.b64decode(encoded["image_data"]))
        np.testing.assert_array_equal(decoded_array[:, :, 3], array[:, :, 3])


class TestSmallImages:
    """Without a private key to store, small images can hold short messages."""

    @pytest.mark.parametrize(("algorithm", "size"), [(AlgorithmType.LSB, 16), (AlgorithmType.DCT, 128)])
    def test_short_message_in_small_image(
        self, client: TestClient, to_image_bytes: ToImageBytes, algorithm: AlgorithmType, size: int
    ) -> None:
        """Test that a short message fits in a small image.

        :param AlgorithmType algorithm: The algorithm to use
        :param int size: Width and height of the image
        """
        encoded = encode(client, to_image_bytes(photo_like(size, size)), algorithm, message="See you at noon")
        assert encoded["status_code"] == 200  # noqa: PLR2004
        assert decode(client, encoded["image_data"], algorithm)["decoded_message"] == "See you at noon"


class TestLargeDctImage:
    """The DCT image from #114, a large PNG that failed to decode."""

    def test_2000_by_2000_png(self, client: TestClient, to_image_bytes: ToImageBytes) -> None:
        """Test a 2000 x 2000 PNG with pure black and white areas, which lost bits with DCT before."""
        encoded = encode(client, to_image_bytes(photo_like(2000, 2000)), AlgorithmType.DCT, message=MOCK_MSG * 20)
        assert encoded["status_code"] == 200  # noqa: PLR2004

        decoded = decode(client, encoded["image_data"], AlgorithmType.DCT)
        assert decoded["decoded_message"] == MOCK_MSG * 20
