class AlreadyExistsError(ValueError):
    pass


class NotExistsError(ValueError):
    pass


class SelfModificationError(ValueError):
    """Пользователь пытается изменить собственный доступ: роли или активность."""
