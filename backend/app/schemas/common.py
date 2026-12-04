from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class APIModel(BaseModel):
    """Base for API request/response bodies: camelCase JSON, unknown keys rejected."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        from_attributes=True,
        serialize_by_alias=True,
    )


class Page[T](APIModel):
    items: list[T]
    total: int = Field(ge=0)
    limit: int
    offset: int
