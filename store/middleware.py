from django.core.cache import cache
from django.http import HttpResponse


class GlobalRateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.limit = 300
        self.period = 60

    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            return x_forwarded_for.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR", "unknown")

    def __call__(self, request):
        ip = self._get_client_ip(request)
        cache_key = f"global_rl:{ip}"

        current = cache.get(cache_key)
        if current is None:
            cache.set(cache_key, 1, timeout=self.period)
        else:
            if current >= self.limit:
                return HttpResponse(
                    "Забагато запитів. Спробуйте пізніше.",
                    status=429,
                    content_type="text/plain; charset=utf-8",
                )
            cache.set(cache_key, current + 1, timeout=self.period)

        return self.get_response(request)

    