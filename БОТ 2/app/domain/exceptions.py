class AppError(Exception):
    pass


class TicketAlreadyTakenError(AppError):
    def __init__(self, executor_name: str):
        self.executor_name = executor_name
        super().__init__(f"Ticket already taken by {executor_name}")


class TicketNotFoundError(AppError):
    pass


class PermissionDeniedError(AppError):
    pass


class ValidationError(AppError):
    pass
