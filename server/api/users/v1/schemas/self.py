from pydantic import BaseModel, Field, field_serializer


class SelfUserResponseModel(BaseModel):
    username: str = Field(title="Имя пользователя в приложении")
    permissions: set[str] = Field(
        default_factory=set, title="Права пользователя в приложении"
    )

    @field_serializer("permissions")
    def _sort(self, value: set[str]) -> list[str]:
        return sorted(value)
