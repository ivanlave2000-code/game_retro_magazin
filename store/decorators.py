from functools import wraps
from django.core.cache import cache
from django.http import HttpResponse


def get_client_ip(request):
  x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
  if x_forwarded_for:
    return x_forwarded_for.split(",")[0].strip()
  return request.META.get("REMOTE_ADDR", "unknown")


def rate_limit(limit=10, period=60):
  """Максимум `limit` запросов за `period` секунд с одного IP."""

  def decorator(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
      ip = get_client_ip(request)
      cache_key = f"rl:{view_func.__name__}:{ip}"
      current = cache.get(cache_key, 0)

      if current >= limit:
        return HttpResponse(
            "Забагато запитів. Спробуйте через хвилину.", status=429
        )

      if current == 0:
        cache.set(cache_key, 1, timeout=period)
      else:
        cache.incr(cache_key)

      return view_func(request, *args, **kwargs)

    return _wrapped_view

  return decorator