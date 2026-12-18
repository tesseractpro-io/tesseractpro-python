from __future__ import annotations

from pydantic import BaseModel, ConfigDict, PrivateAttr


class APIModel(BaseModel):
    """Base of every API model.

    Unknown response fields are ignored (additive changes within v1), fields
    are read and written by their JSON names (`global`), and resources read
    over REST remember the `ETag` they came with.
    """

    model_config = ConfigDict(
        extra="ignore",
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )

    _etag: str | None = PrivateAttr(default=None)

    @property
    def etag(self) -> str | None:
        """The resource's `ETag` when it was read or written over REST, else `None`.

        Pass the resource as `if_match` to make a change conditional on it.
        """
        return self._etag
