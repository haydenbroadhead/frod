"""Provides the 'branding' for the application."""

from typing_extensions import Final

from .. import __version__

ORGANISATION_TITLE: Final[str] = "Textualize"
"""The organisation title."""

ORGANISATION_URL: Final[str] = "https://www.textualize.io/"
"""The organisation URL."""

PACKAGE_NAME: Final[str] = "frod"
"""The name of the package."""

APPLICATION_TITLE: Final[str] = "Frod"
"""The title of the application."""

REPOSITORY: Final[str] = "haydenbroadhead/frod"
"""Frod's GitHub repository, as owner/name."""

REPOSITORY_URL: Final[str] = f"https://github.com/{REPOSITORY}"
"""Frod's home page."""

UPSTREAM_TITLE: Final[str] = "Frogmouth"
"""The project Frod is forked from."""

UPSTREAM_URL: Final[str] = "https://github.com/Textualize/frogmouth"
"""The upstream project's home page."""

FORKED_FROM: Final[str] = f"a fork of [{UPSTREAM_TITLE}]({UPSTREAM_URL}) by Textualize"
"""The one-line credit, in Markdown, wherever Frod introduces itself."""

USER_AGENT: Final[str] = f"{PACKAGE_NAME} v{__version__}"
"""The user agent to use when making web requests."""

DISCORD: Final[str] = "https://discord.gg/Enf6Z3qhVr"
"""The link to the Textualize Discord server."""

TEXTUAL_URL: Final[str] = "https://textual.textualize.io/"
"""The URL people should visit to find out more about Textual."""
