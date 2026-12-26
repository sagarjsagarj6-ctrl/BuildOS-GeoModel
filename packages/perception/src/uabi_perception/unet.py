"""Configurable U-Net definition shared by training and CPU inference."""

from __future__ import annotations

from typing import Any

try:
    import torch
    from torch import nn
except ImportError:  # pragma: no cover - optional inference/training environment
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]


if nn is not None:

    class _Block(nn.Module):
        def __init__(self, incoming: int, outgoing: int) -> None:
            super().__init__()
            self.layers = nn.Sequential(
                nn.Conv2d(incoming, outgoing, 3, padding=1, bias=False),
                nn.BatchNorm2d(outgoing),
                nn.ReLU(inplace=True),
                nn.Conv2d(outgoing, outgoing, 3, padding=1, bias=False),
                nn.BatchNorm2d(outgoing),
                nn.ReLU(inplace=True),
            )

        def forward(self, value: Any) -> Any:
            return self.layers(value)

    class UNet(nn.Module):
        """U-Net with configurable channels and randomly initialized encoder."""

        def __init__(
            self,
            in_channels: int = 3,
            num_classes: int = 7,
            channels: tuple[int, ...] = (32, 64, 128, 256),
        ) -> None:
            super().__init__()
            if in_channels <= 0 or num_classes < 2 or len(channels) < 2:
                raise ValueError("U-Net requires positive channels, >=2 classes, and >=2 levels")
            if any(channel <= 0 for channel in channels):
                raise ValueError("U-Net feature channel widths must be positive")
            self.encoders = nn.ModuleList()
            previous = in_channels
            for count in channels:
                self.encoders.append(_Block(previous, count))
                previous = count
            self.pool = nn.MaxPool2d(2)
            self.decoders = nn.ModuleList()
            for index in range(len(channels) - 1, 0, -1):
                self.decoders.append(
                    _Block(channels[index] + channels[index - 1], channels[index - 1])
                )
            self.head = nn.Conv2d(channels[0], num_classes, kernel_size=1)

        def forward(self, value: Any) -> Any:
            skips = []
            for index, encoder in enumerate(self.encoders):
                value = encoder(value)
                skips.append(value)
                if index < len(self.encoders) - 1:
                    value = self.pool(value)
            for decoder, skip in zip(self.decoders, reversed(skips[:-1]), strict=True):
                value = nn.functional.interpolate(
                    value, size=skip.shape[-2:], mode="bilinear", align_corners=False
                )
                value = decoder(torch.cat((skip, value), dim=1))
            return self.head(value)
else:

    class UNet:  # type: ignore[no-redef]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise RuntimeError("PyTorch is required for U-Net training and inference")
