from decimal import Decimal
from .models import Game


class SessionCart:
    SESSION_KEY = 'game_vault_cart'

    def __init__(self, request):
        self.session = request.session
        self._cart = self.session.setdefault(self.SESSION_KEY, {})

    def mutate(self, game_id: int, delta: int = 1):
        """Единый метод изменения количества: +1 добавляет, -1 уменьшает, 0 удаляет."""
        gid = str(game_id)
        current = self._cart.get(gid, 0) + delta
        if current <= 0:
            self._cart.pop(gid, None)
        else:
            self._cart[gid] = current
        self.session.modified = True

    def clear(self):
        self.session.pop(self.SESSION_KEY, None)
        self.session.modified = True

    def __contains__(self, game_id: int) -> bool:
        return str(game_id) in self._cart

    def __len__(self) -> int:
        return sum(self._cart.values())

    def __iter__(self):
        """Ленивая генерация позиций корзины с подгрузкой объектов из БД за 1 SQL-запрос."""
        games = Game.objects.in_bulk(map(int, self._cart.keys()))
        for gid_str, qty in list(self._cart.items()):
            game = games.get(int(gid_str))
            if not game:
                continue
            yield {
                'game': game,
                'qty': qty,
                'subtotal': game.price * qty,
            }

    @property
    def total_price(self) -> Decimal:
        return sum((item['subtotal'] for item in self), Decimal('0.00'))