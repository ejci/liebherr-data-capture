import os
import sys

from dotenv import load_dotenv

from . import config, logger


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    load_dotenv(".env")
    log = logger.setup()
    if argv[:1] == ["probe"]:
        key = os.getenv("LIEBHERR_API_KEY")
        if not key:
            log.error("missing environment variables: LIEBHERR_API_KEY")
            return 1
        from .probe import probe

        return probe(key)
    try:
        settings = config.load()
    except config.ConfigError as err:
        log.error(str(err))
        return 1
    from .app import run

    return run(settings)


if __name__ == "__main__":
    sys.exit(main())
