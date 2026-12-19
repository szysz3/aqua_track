#!/usr/bin/env python3
"""
Production WS2812B / NeoPixel ring driver for Raspberry Pi Zero 2 W (GPIO 18 / PWM0).

Drives `rpi_ws281x.PixelStrip` directly via the BCM2835/BCM2710 PWM0/DMA controller.
Requirements on Pi Zero 2 W:
  1. Run as root (`sudo` or systemd `User=root`) for `/dev/mem` PWM/DMA access.
  2. Disable onboard audio (`dtparam=audio=off` in `/boot/firmware/config.txt`)
     so `snd_bcm2835` does not conflict with PWM0 on GPIO 18.
"""

import argparse
import logging
import os
import time
from typing import Iterable, Optional, Tuple

logger = logging.getLogger(__name__)

NUM_PIXELS = 16
DEFAULT_GPIO_PIN = 18
DEFAULT_LED_FREQ_HZ = 800000
DEFAULT_LED_DMA = 10
DEFAULT_LED_CHANNEL = 0
DEFAULT_ACTIVE_INDICES = (1, 2, 3, 12, 13, 14)
DEFAULT_WARM_WHITE = (255, 200, 160)


def _clamp_brightness(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _clamp_rgb(color: Tuple[int, int, int]) -> Tuple[int, int, int]:
    return (
        max(0, min(255, int(color[0]))),
        max(0, min(255, int(color[1]))),
        max(0, min(255, int(color[2]))),
    )


class NeoPixelController:
    """
    Controls the 16-LED WS2812B NeoPixel ring (`WCMCU-2812B-16`) around the Arducam M12 lens.
    Supports lighting an asymmetric subset of pixels at low warm-white brightness to
    eliminate circular glare on the Sensus 820 glass and cut peak draw from ~960 mA to ~65 mA.
    """

    def __init__(
        self,
        pin_num: int = DEFAULT_GPIO_PIN,
        num_pixels: int = NUM_PIXELS,
        brightness: float = 0.22,
    ) -> None:
        self.pin_num = int(pin_num)
        self.num_pixels = int(num_pixels)
        self.brightness = _clamp_brightness(brightness)
        self.backend: str = "none"
        self.init_error: Optional[str] = None
        self._strip = None
        self._ws281x_color = None

        self._init_driver()

    @property
    def available(self) -> bool:
        return self.backend != "none"

    def _init_driver(self) -> None:
        try:
            from rpi_ws281x import (  # type: ignore
                Color,
                PixelStrip,
                WS2811_STRIP_GRB,
            )

            strip = PixelStrip(
                self.num_pixels,
                self.pin_num,
                DEFAULT_LED_FREQ_HZ,
                DEFAULT_LED_DMA,
                False,
                int(round(self.brightness * 255)),
                DEFAULT_LED_CHANNEL,
                WS2811_STRIP_GRB,
            )
            strip.begin()
            self._strip = strip
            self._ws281x_color = Color
            self.backend = "rpi_ws281x"
            self.off()
            logger.info(
                "NeoPixel initialized via rpi_ws281x (GPIO %d, %d LEDs, brightness=%.2f)",
                self.pin_num,
                self.num_pixels,
                self.brightness,
            )
            return
        except Exception as exc:
            self.init_error = f"rpi_ws281x: {exc}"

        hint = ""
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            hint = " (hint: run with sudo / root for GPIO 18 PWM/DMA access)"
        logger.warning(
            "NeoPixel unavailable (%s)%s; continuing without LEDs",
            self.init_error,
            hint,
        )

    def illuminate(
        self,
        active_indices: Optional[Iterable[int]] = None,
        color: Tuple[int, int, int] = DEFAULT_WARM_WHITE,
        brightness: Optional[float] = None,
    ) -> None:
        if not self.available or self._strip is None:
            return

        r, g, b = _clamp_rgb(color)
        indices = (
            list(active_indices)
            if active_indices is not None
            else list(DEFAULT_ACTIVE_INDICES)
        )
        if brightness is not None:
            self.brightness = _clamp_brightness(brightness)

        try:
            self._strip.setBrightness(int(round(self.brightness * 255)))
            off_color = self._ws281x_color(0, 0, 0)
            on_color = self._ws281x_color(r, g, b)
            for i in range(self.num_pixels):
                self._strip.setPixelColor(i, off_color)
            for idx in indices:
                i = int(idx)
                if 0 <= i < self.num_pixels:
                    self._strip.setPixelColor(i, on_color)
            self._strip.show()
        except Exception as exc:
            logger.error("Failed to illuminate NeoPixels (%s): %s", self.backend, exc)

    def off(self) -> None:
        if not self.available or self._strip is None:
            return
        try:
            off_color = self._ws281x_color(0, 0, 0)
            for i in range(self.num_pixels):
                self._strip.setPixelColor(i, off_color)
            self._strip.show()
        except Exception as exc:
            logger.error("Failed to turn off NeoPixels (%s): %s", self.backend, exc)

    def close(self) -> None:
        self.off()
        self._strip = None
        self.backend = "none"


def _cli() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Bench-test the 16-LED NeoPixel ring on GPIO 18")
    parser.add_argument("--test", action="store_true", help="Illuminate anti-glare LEDs for 2.5 seconds")
    parser.add_argument("--all", action="store_true", help="Illuminate all 16 LEDs instead of the 6-LED subset")
    parser.add_argument("--off", action="store_true", help="Turn all 16 LEDs off and exit")
    parser.add_argument("--brightness", type=float, default=0.22, help="Brightness 0.0-1.0 (default: 0.22)")
    parser.add_argument("--duration", type=float, default=2.5, help="Seconds to stay lit (default: 2.5)")
    args = parser.parse_args()

    if not (args.test or args.all or args.off):
        parser.print_help()
        raise SystemExit(2)

    leds = NeoPixelController(brightness=args.brightness)
    if not leds.available:
        logger.error(
            "LED ring test FAILED: %s. Ensure you run with `sudo`, `dtparam=audio=off` is in "
            "/boot/firmware/config.txt, and `rpi-ws281x` is installed in aqua_env.",
            leds.init_error,
        )
        raise SystemExit(1)

    if args.off:
        leds.close()
        logger.info("All LEDs turned off cleanly.")
        return

    indices = list(range(NUM_PIXELS)) if args.all else list(DEFAULT_ACTIVE_INDICES)
    logger.info("Driver=%s | Lighting LEDs %s at brightness=%.2f for %.1fs...", leds.backend, indices, args.brightness, args.duration)
    try:
        leds.illuminate(active_indices=indices, brightness=args.brightness)
        time.sleep(max(0.2, args.duration))
    finally:
        leds.close()
    logger.info("LED ring test PASSED (LEDs turned off cleanly).")


if __name__ == "__main__":
    _cli()
