"""Unit tests for the python_steganographer.algorithm.dct module."""

from collections.abc import Callable
from unittest.mock import patch

import numpy as np
import pytest
from numpy.typing import NDArray

from python_steganographer.algorithm import DCTAlgorithm
from python_steganographer.errors import SteganographyError
from python_steganographer.models import ImageConfig


class TestHelperFunctions:
    """Test the DCT helper functions."""

    def test_apply_dct_2d_basic(self) -> None:
        """Test basic 2D DCT application."""
        # Create a simple 8x8 block
        block = np.full((8, 8), 128, dtype=np.float64)

        # Apply DCT
        dct_result = DCTAlgorithm.apply_dct_2d(block)

        # Should return same shape
        assert dct_result.shape == (8, 8)

        # For a constant block, only DC component should be non-zero
        assert dct_result[0, 0] != 0  # DC component

        # Other components should be very small (near zero)
        assert np.allclose(dct_result[1:, :], 0, atol=1e-10)
        assert np.allclose(dct_result[0, 1:], 0, atol=1e-10)

    def test_apply_idct_2d_basic(self) -> None:
        """Test basic 2D inverse DCT application."""
        # Create DCT coefficients with only DC component
        dct_block = np.zeros((8, 8), dtype=np.float64)
        dct_block[0, 0] = 1024.0  # DC value for constant 128

        # Apply inverse DCT
        result = DCTAlgorithm.apply_idct_2d(dct_block)

        # Should return same shape
        assert result.shape == (8, 8)

        # Should reconstruct to approximately constant value
        expected = np.full((8, 8), 128.0)
        assert np.allclose(result, expected, atol=1e-10)

    def test_dct_idct_roundtrip(self) -> None:
        """Test that DCT followed by IDCT reconstructs the original."""
        # Create a random 8x8 block
        rng = np.random.default_rng(42)
        original_block = rng.random((8, 8)).astype(np.float64) * 255

        # Apply DCT then IDCT
        dct_result = DCTAlgorithm.apply_dct_2d(original_block)
        reconstructed = DCTAlgorithm.apply_idct_2d(dct_result)

        # Should be very close to original
        assert np.allclose(original_block, reconstructed, atol=1e-10)

    def test_block_origins_exact_division(self, dct_algorithm: DCTAlgorithm) -> None:
        """Test listing blocks when the image size is exactly divisible by the block size."""
        assert dct_algorithm.block_origins((16, 16)) == [(0, 0), (0, 8), (8, 0), (8, 8)]

    def test_block_origins_non_exact_division(self, dct_algorithm: DCTAlgorithm) -> None:
        """Test that only complete blocks are listed."""
        assert dct_algorithm.block_origins((15, 23)) == [(0, 0), (0, 8)]

    @pytest.mark.parametrize(
        ("coeff", "expected"),
        [
            (10.5, 0),
            (15.3, 20),
            (20.7, 20),
            (25.1, 20),
        ],
    )
    def test_embed_bit_in_dct_coefficient_bit(self, coeff: float, expected: int) -> None:
        """Test embedding bit in DCT coefficient."""
        quantization = 10
        assert DCTAlgorithm.embed_bit_in_dct_coefficient(coeff, 0, quantization) == expected

    @pytest.mark.parametrize(
        ("coeff", "expected"),
        [
            (10.5, 1),  # Quantizes to 1, which is odd
            (15.3, 0),  # Quantizes to 2, which is even
            (20.7, 0),  # Quantizes to 2, which is even
            (25.1, 1),  # Quantizes to 3, which is odd
        ],
    )
    def test_extract_bit_from_dct_coefficient(self, coeff: float, expected: int) -> None:
        """Test extracting bit from quantized coefficient."""
        result = DCTAlgorithm.extract_bit_from_dct_coefficient(coeff, 10)
        assert result == expected

    def test_embedding_extraction_roundtrip(self) -> None:
        """Test that embedding and extraction work together."""
        test_coeff = 17.3
        quantization = 10

        # Test both bits
        for bit in [0, 1]:
            embedded = DCTAlgorithm.embed_bit_in_dct_coefficient(test_coeff, bit, quantization)
            extracted = DCTAlgorithm.extract_bit_from_dct_coefficient(embedded, quantization)
            assert extracted == bit


class TestAlgorithm:
    """Test the DCTAlgorithm class."""

    def test_initialization_invalid_block_size(self, mock_image_config: ImageConfig) -> None:
        """Test that invalid block size raises ValueError."""
        # Block size must be positive power of 2
        with pytest.raises(ValueError, match="block_size must be a positive power of 2"):
            DCTAlgorithm(
                block_size=0,
                dct_coefficient=mock_image_config.dct_coefficient,
                quantization_factor=mock_image_config.dct_quantization_factor,
            )

        with pytest.raises(ValueError, match="block_size must be a positive power of 2"):
            DCTAlgorithm(
                block_size=7,
                dct_coefficient=mock_image_config.dct_coefficient,
                quantization_factor=mock_image_config.dct_quantization_factor,
            )  # Not power of 2

        with pytest.raises(ValueError, match="block_size must be a positive power of 2"):
            DCTAlgorithm(
                block_size=-8,
                dct_coefficient=mock_image_config.dct_coefficient,
                quantization_factor=mock_image_config.dct_quantization_factor,
            )

    def test_initialization_invalid_dct_coefficient(self, mock_image_config: ImageConfig) -> None:
        """Test that invalid DCT coefficient raises ValueError."""
        # DCT coefficient must be in valid range
        with pytest.raises(ValueError, match="dct_coefficient must be between"):
            DCTAlgorithm(
                dct_coefficient=0,
                block_size=mock_image_config.dct_block_size,
                quantization_factor=mock_image_config.dct_quantization_factor,
            )  # Too low

        with pytest.raises(ValueError, match="dct_coefficient must be between"):
            DCTAlgorithm(
                dct_coefficient=64,
                block_size=mock_image_config.dct_block_size,
                quantization_factor=mock_image_config.dct_quantization_factor,
            )  # Too high for 8x8 blocks

    def test_initialization_invalid_quantization_factor(self, mock_image_config: ImageConfig) -> None:
        """Test that invalid quantization factor raises ValueError."""
        with pytest.raises(ValueError, match="quantization_factor must be positive"):
            DCTAlgorithm(
                quantization_factor=0,
                block_size=mock_image_config.dct_block_size,
                dct_coefficient=mock_image_config.dct_coefficient,
            )

        with pytest.raises(ValueError, match="quantization_factor must be positive"):
            DCTAlgorithm(
                quantization_factor=-5,
                block_size=mock_image_config.dct_block_size,
                dct_coefficient=mock_image_config.dct_coefficient,
            )

    def test_embed_data_basic(self, dct_algorithm: DCTAlgorithm, mock_image_channel: NDArray[np.uint8]) -> None:
        """Test basic data embedding."""
        test_message = "Hi"

        # Embed message
        modified_channel = dct_algorithm.embed_data(mock_image_channel, test_message)

        # Should return same shape and dtype
        assert modified_channel.shape == mock_image_channel.shape
        assert modified_channel.dtype == mock_image_channel.dtype

        # Should be different from original (unless extremely unlikely)
        assert not np.array_equal(modified_channel, mock_image_channel)

    def test_embed_data_empty_message(self, dct_algorithm: DCTAlgorithm, mock_image_channel: NDArray[np.uint8]) -> None:
        """Test embedding empty message."""
        # Should work without error
        modified_channel = dct_algorithm.embed_data(mock_image_channel, "")

        # Should return same shape
        assert modified_channel.shape == mock_image_channel.shape

    def test_embed_data_message_too_large(
        self, dct_algorithm: DCTAlgorithm, mock_image_channel: NDArray[np.uint8]
    ) -> None:
        """Test that embedding too large message raises error."""
        large_message = "A" * 1000

        with pytest.raises(ValueError, match="Message too large for image"):
            dct_algorithm.embed_data(mock_image_channel, large_message)

    def test_extract_data_basic(self, dct_algorithm: DCTAlgorithm, mock_image_channel: NDArray[np.uint8]) -> None:
        """Test basic data extraction."""
        # Should be able to extract from any channel without error
        result = dct_algorithm.extract_data(mock_image_channel)

        # Should return a string
        assert isinstance(result, str)

    @pytest.mark.parametrize(
        "message",
        [
            "Hello",
            "123",
            "!@#$% ",
            "A",
        ],
    )
    def test_embed_extract_roundtrip(
        self, dct_algorithm: DCTAlgorithm, mock_image_channel: NDArray[np.uint8], message: str
    ) -> None:
        """Test roundtrip with various message types."""
        modified_channel = dct_algorithm.embed_data(mock_image_channel, message)
        extracted = dct_algorithm.extract_data(modified_channel)
        assert message in extracted

    def test_embed_extract_roundtrip_non_square_image(self, dct_algorithm: DCTAlgorithm) -> None:
        """Test with non-square image."""
        # Create rectangular image
        rect_image = np.full((32, 64), 128, dtype=np.uint8)
        message = "Hi"  # Shorter message to fit in 32 blocks (4 chars + null = 35 bits > 32)

        # Should work fine
        modified = dct_algorithm.embed_data(rect_image, message)
        extracted = dct_algorithm.extract_data(modified)
        assert message in extracted

    @pytest.mark.parametrize(
        "pixel_values",
        [
            pytest.param(lambda shape: np.zeros(shape, dtype=np.uint8), id="black"),
            pytest.param(lambda shape: np.full(shape, 255, dtype=np.uint8), id="white"),
            pytest.param(
                lambda shape: np.indices(shape).sum(axis=0).astype(np.uint8) % 2 * 255,
                id="black and white pixels",
            ),
            pytest.param(
                lambda shape: np.tile(np.linspace(0, 255, shape[1]), (shape[0], 1)).astype(np.uint8), id="gradient"
            ),
        ],
    )
    def test_embed_extract_roundtrip_extreme_pixels(
        self, dct_algorithm: DCTAlgorithm, pixel_values: Callable[[tuple[int, int]], NDArray[np.uint8]]
    ) -> None:
        """Test that a message at full capacity reads back from pure black and white pixels.

        Clipping to 0-255 used to undo the change to the coefficient there, so the message came back wrong.

        :param Callable pixel_values: Function that makes a channel of the given shape
        """
        channel = pixel_values((128, 128))
        message = "".join(chr(ord("A") + i % 58) for i in range(dct_algorithm.calculate_capacity(channel.shape)))

        modified = dct_algorithm.embed_data(channel, message)

        assert dct_algorithm.extract_data(modified) == message

    def test_embed_data_changes_only_blocks_with_bits(
        self, dct_algorithm: DCTAlgorithm, mock_image_channel: NDArray[np.uint8]
    ) -> None:
        """Test that blocks after the message keep their pixel values exactly."""
        message = "Hi"
        num_blocks = (len(message) + 1) * 7

        modified = dct_algorithm.embed_data(mock_image_channel, message)

        unused = dct_algorithm.block_origins(mock_image_channel.shape)[num_blocks:]
        assert unused
        for row, col in unused:
            np.testing.assert_array_equal(
                modified[row : row + 8, col : col + 8], mock_image_channel[row : row + 8, col : col + 8]
            )

    def test_embed_bit_in_block_raises_when_bit_does_not_read_back(self, dct_algorithm: DCTAlgorithm) -> None:
        """Test that a block that can't hold a bit raises instead of storing the wrong bit."""
        block = np.full((8, 8), 128, dtype=np.float64)
        with (
            patch.object(DCTAlgorithm, "extract_bit_from_dct_coefficient", return_value=0),
            pytest.raises(SteganographyError, match="can't hold the message with DCT"),
        ):
            dct_algorithm.embed_bit_in_block(block, 1)

    def test_extract_data_stops_at_null_terminator(
        self, dct_algorithm: DCTAlgorithm, mock_image_channel: NDArray[np.uint8]
    ) -> None:
        """Test that only the blocks holding the message and its terminator are read."""
        message = "Hi"
        modified = dct_algorithm.embed_data(mock_image_channel, message)

        with patch.object(DCTAlgorithm, "apply_dct_2d", wraps=DCTAlgorithm.apply_dct_2d) as mock_dct:
            assert dct_algorithm.extract_data(modified) == message

        assert mock_dct.call_count == (len(message) + 1) * 7

    @pytest.mark.parametrize(
        ("shape", "expected_capacity"),
        [
            ((16, 16), max(0, (16 // 8) * (16 // 8) - 7) // 7),  # (4-7)//7 = 0
            ((32, 32), max(0, (32 // 8) * (32 // 8) - 7) // 7),  # (16-7)//7 = 1
            ((128, 128), max(0, (128 // 8) * (128 // 8) - 7) // 7),  # (256-7)//7 = 35
        ],
    )
    def test_calculate_capacity(
        self, dct_algorithm: DCTAlgorithm, shape: tuple[int, int], expected_capacity: int
    ) -> None:
        """Test capacity calculation for different image sizes."""
        capacity = dct_algorithm.calculate_capacity(shape)
        assert capacity == expected_capacity

    def test_calculate_capacity_invalid_dimensions(self, dct_algorithm: DCTAlgorithm) -> None:
        """Test that invalid dimensions raise ValueError."""
        with pytest.raises(ValueError, match="DCT algorithm requires 2D channel shape"):
            dct_algorithm.calculate_capacity((64,))  # 1D

        with pytest.raises(ValueError, match="DCT algorithm requires 2D channel shape"):
            dct_algorithm.calculate_capacity((64, 64, 3))  # 3D
