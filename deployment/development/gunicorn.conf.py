from server.logging import LOGGING

logconfig_dict = LOGGING

from server import hooks

bind = "0.0.0.0:8080"

worker_class = "asgi"  # Стандартные классы воркеров некорректно работают в debug'е
workers = 1
keepalive = 5
timeout = 0  # Чтобы во время процесса debug'а оркестратор не убил воркер
graceful_timeout = 30

asgi_loop = "uvloop"
asgi_lifespan = "auto"

post_worker_init = hooks.on_post_worker_init
