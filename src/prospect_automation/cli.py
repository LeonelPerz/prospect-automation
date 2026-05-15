from __future__ import annotations

import logging

import typer

from prospect_automation.logging_config import setup_logging
from prospect_automation.pipeline import run_enrich, run_score
from prospect_automation.settings import Settings

app = typer.Typer(no_args_is_help=True)
log = logging.getLogger(__name__)


@app.callback()
def _main(
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Muestra logs detallados (DEBUG)",
    ),
) -> None:
    setup_logging(verbose=verbose)


@app.command()
def enriquecer(
    forzar: bool = typer.Option(
        False,
        "--forzar",
        help="Reprocesa aunque exista enriquecimiento previo",
    ),
) -> None:
    settings = Settings()
    log.info("Comando enriquecer (forzar=%s)", forzar)
    run_enrich(settings, forzar=forzar)


@app.command()
def puntuar(
    forzar: bool = typer.Option(
        False,
        "--forzar",
        help="Reprocesa aunque exista puntuación previa",
    ),
) -> None:
    settings = Settings()
    log.info("Comando puntuar (forzar=%s)", forzar)
    run_score(settings, forzar=forzar)


@app.command()
def todo(
    forzar: bool = typer.Option(
        False,
        "--forzar",
        help="Reprocesa enriquecimiento y puntuación",
    ),
) -> None:
    settings = Settings()
    log.info("Comando todo: enriquecer + puntuar (forzar=%s)", forzar)
    run_enrich(settings, forzar=forzar)
    run_score(settings, forzar=forzar)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
