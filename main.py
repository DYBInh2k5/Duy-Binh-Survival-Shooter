import asyncio

import pygame

from game.app import Game


async def main() -> None:
    _ = pygame.__name__
    game = Game()
    await game.run()


if __name__ == "__main__":
    asyncio.run(main())
