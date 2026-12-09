"""Helpers for handing a database URL to Alembic."""


def escape_for_alembic_config(url: str) -> str:
    """Escape ``%`` so Alembic's config parser stores the URL verbatim.

    ``alembic.config.Config.set_main_option`` goes through ``ConfigParser``,
    which treats ``%`` as interpolation. A password holding a percent-encoded
    character (``p%40ss`` for ``p@ss``) would otherwise raise
    ``InterpolationSyntaxError`` or silently change the URL. Reading the
    option back (``get_main_option`` or ``get_section``) undoes the escape,
    so the engine sees the original URL.
    """
    return url.replace("%", "%%")
