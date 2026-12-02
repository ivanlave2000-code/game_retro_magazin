from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db.models import Avg, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from .decorators import rate_limit
from .models import (
    CustomUser,
    Game,
    Order,
    OrderItem,
    PromoCode,
    Review,
    ShippingAddress,
)


def _get_disabled_game_ids(request):
  return set(request.session.get("disabled_games", []))


def _has_admin_access(user):
  return bool(user.is_authenticated and (user.is_staff or user.is_superuser))


def index(request):
  Game.objects.get_or_create(
      title="Cyberpunk 2077: Phantom Liberty",
      defaults={
          "description": "Крута RPG в кіберпанковому світі",
          "price": 29.99,
          "genre": "RPG / Action",
          "release_year": 2023,
      },
  )

  query = (request.GET.get("q") or "").strip()
  selected_genre = (request.GET.get("genre") or "").strip()

  games = Game.objects.all()

  if query:
    games = games.filter(
        Q(title__icontains=query) | Q(description__icontains=query)
    )

  if selected_genre and selected_genre.lower() != "all":
    games = games.filter(genre__icontains=selected_genre)

  genres = (
      Game.objects.exclude(genre__isnull=True)
      .exclude(genre="")
      .values_list("genre", flat=True)
      .distinct()
  )

  return render(
      request,
      "store/index.html",
      {
          "games": games,
          "genres": genres,
          "search_query": query,
          "selected_genre": selected_genre,
          "disabled_game_ids": _get_disabled_game_ids(request),
      },
  )


def game_detail(request, game_id):
  game = get_object_or_404(Game, id=game_id)
  reviews = game.reviews.select_related("user").all()
  avg_rating = reviews.aggregate(avg=Avg("rating"))["avg"]
  user_review = (
      reviews.filter(user=request.user).first()
      if request.user.is_authenticated
      else None
  )

  buyer_ids = set(
      Order.objects.filter(
          paid=True,
          items__game=game,
          user_id__isnull=False,
      ).values_list("user_id", flat=True)
  )

  return render(
      request,
      "store/game_detail.html",
      {
          "game": game,
          "reviews": reviews,
          "avg_rating": round(avg_rating, 1) if avg_rating else None,
          "user_review": user_review,
          "buyer_ids": buyer_ids,
          "disabled_game_ids": _get_disabled_game_ids(request),
      },
  )


@login_required
@rate_limit(limit=5, period=60)
def add_review(request, game_id):
  game = get_object_or_404(Game, id=game_id)

  if request.method == "POST":
    rating = int(request.POST.get("rating", 5))
    if rating < 1 or rating > 5:
      rating = 5
    comment = (request.POST.get("comment") or "").strip()

    if comment:
      Review.objects.update_or_create(
          game=game,
          user=request.user,
          defaults={"rating": rating, "comment": comment},
      )

  return redirect("game_detail", game_id=game.id)


# --- СПИСОК БАЖАНОГО (WISHLIST) ---


def wishlist_view(request):
  wishlist_ids = request.session.get("wishlist", [])
  games = Game.objects.filter(id__in=wishlist_ids)
  order_map = {game_id: idx for idx, game_id in enumerate(wishlist_ids)}
  games = sorted(games, key=lambda g: order_map.get(g.id, 999))

  return render(request, "store/wishlist.html", {"games": games})


def toggle_wishlist(request, game_id):
  game = get_object_or_404(Game, id=game_id)
  wishlist = request.session.get("wishlist", [])

  if game.id in wishlist:
    wishlist.remove(game.id)
  else:
    wishlist.append(game.id)

  request.session["wishlist"] = wishlist
  next_url = request.META.get("HTTP_REFERER")
  if next_url:
    return redirect(next_url)
  return redirect("wishlist_view")


def remove_from_wishlist(request, game_id):
  wishlist = request.session.get("wishlist", [])
  if game_id in wishlist:
    wishlist.remove(game_id)
    request.session["wishlist"] = wishlist
  return redirect("wishlist_view")


# --- АВТОРИЗАЦИЯ И ПРОФИЛЬ ---


@rate_limit(limit=5, period=60)
def login_view(request):
  if request.method == "POST":
    username = request.POST.get("username")
    password = request.POST.get("password")
    user = authenticate(request, username=username, password=password)
    if user is not None:
      login(request, user)
      return redirect("index")
    return render(
        request,
        "store/login.html",
        {"error": "Неправильний логін або пароль!"},
    )
  return render(request, "store/login.html")


def register_view(request):
  if request.method == "POST":
    username = request.POST.get("username")
    password = request.POST.get("password")
    gamer_tag = request.POST.get("gamer_tag")

    if CustomUser.objects.filter(username=username).exists():
      return render(
          request,
          "store/register.html",
          {"error": "Користувач з таким ім'ям вже існує!"},
      )

    user = CustomUser.objects.create_user(
        username=username, password=password, gamer_tag=gamer_tag
    )
    login(request, user)
    return redirect("index")

  return render(request, "store/register.html")


def logout_view(request):
  logout(request)
  return redirect("index")


def _make_game_key(user_id, order_id, item_id):
  raw = f"{user_id}:{order_id}:{item_id}:retro-cyber-vault".encode()
  digest = hashlib.sha256(raw).hexdigest().upper()
  return f"CYBER-{digest[:4]}-{digest[4:8]}"


@login_required
def profile_view(request):
  orders = (
      Order.objects.filter(user=request.user, paid=True)
      .prefetch_related("items__game", "shipping_address")
      .order_by("-id")
  )

  library = []
  seen_game_ids = set()

  for order in orders:
    for item in order.items.all():
      key = _make_game_key(request.user.id, order.id, item.id)
      if item.game.id not in seen_game_ids:
        seen_game_ids.add(item.game.id)
        library.append({
            "game": item.game,
            "key": key,
            "order_id": order.id,
        })

  return render(
      request,
      "store/profile.html",
      {
          "orders": orders,
          "library": library,
      },
  )


# --- ЛОГИКА КОРЗИНЫ ---


def cart_view(request):
  cart = request.session.get("cart", {})
  cart_items = []
  total_price = Decimal("0.00")

  for game_id, quantity in cart.items():
    game = get_object_or_404(Game, id=game_id)
    subtotal = game.price * quantity
    total_price += subtotal
    cart_items.append(
        {"game": game, "quantity": quantity, "subtotal": subtotal}
    )

  return render(
      request,
      "store/cart.html",
      {"cart_items": cart_items, "total_price": total_price},
  )


def add_to_cart(request, game_id):
  game = get_object_or_404(Game, id=game_id)
  if game.id in _get_disabled_game_ids(request):
    return redirect("index")

  cart = request.session.get("cart", {})
  cart[str(game_id)] = cart.get(str(game_id), 0) + 1
  request.session["cart"] = cart
  return redirect("cart_view")


def remove_from_cart(request, game_id):
  cart = request.session.get("cart", {})
  if str(game_id) in cart:
    del cart[str(game_id)]
    request.session["cart"] = cart
  return redirect("cart_view")


# --- ОФОРМЛЕНИЕ ЗАКАЗА И ПРОМОКОДЫ ---


def _get_cart_summary(request):
  cart = request.session.get("cart", {})
  cart_items = []
  subtotal_price = Decimal("0.00")

  for game_id, quantity in cart.items():
    game = get_object_or_404(Game, id=game_id)
    line_total = game.price * quantity
    subtotal_price += line_total
    cart_items.append(
        {"game": game, "quantity": quantity, "subtotal": line_total}
    )

  promo_code_str = request.session.get("promo_code")
  applied_promo = None
  discount_percent = 0
  discount_amount = Decimal("0.00")

  if promo_code_str:
    promo = PromoCode.objects.filter(
        code__iexact=promo_code_str, active=True
    ).first()
    if promo:
      applied_promo = promo
      discount_percent = promo.discount_percent
      raw_discount = subtotal_price * Decimal(discount_percent) / Decimal("100")
      discount_amount = raw_discount.quantize(
          Decimal("0.01"), rounding=ROUND_HALF_UP
      )
    else:
      request.session.pop("promo_code", None)

  total_price = subtotal_price - discount_amount
  if total_price < Decimal("0.00"):
    total_price = Decimal("0.00")

  return {
      "cart_items": cart_items,
      "subtotal_price": subtotal_price,
      "applied_promo": applied_promo,
      "discount_percent": discount_percent,
      "discount_amount": discount_amount,
      "total_price": total_price,
  }


@login_required
def checkout_apply_promo(request):
  if request.method == "POST":
    code_input = (request.POST.get("promo_code") or "").strip().upper()
    if not code_input:
      request.session["promo_error"] = "Введіть промокод!"
      return redirect("checkout_view")

    promo = PromoCode.objects.filter(code__iexact=code_input, active=True).first()
    if promo:
      request.session["promo_code"] = promo.code
      request.session.pop("promo_error", None)
    else:
      request.session.pop("promo_code", None)
      request.session["promo_error"] = (
          f"Промокод '{code_input}' не знайдено або він неактивний."
      )

  return redirect("checkout_view")


@login_required
def checkout_clear_promo(request):
  request.session.pop("promo_code", None)
  request.session.pop("promo_error", None)
  return redirect("checkout_view")


@login_required
def checkout_view(request):
  summary = _get_cart_summary(request)
  if not summary["cart_items"]:
    return redirect("cart_view")

  if request.method == "POST":
    address = ShippingAddress.objects.create(
        user=request.user,
        full_name=request.POST.get("full_name"),
        email=request.POST.get("email"),
        phone=request.POST.get("phone"),
    )

    promo_label = (
        f"{summary['applied_promo'].code} (-{summary['discount_percent']}%)"
        if summary["applied_promo"]
        else None
    )

    order = Order.objects.create(
        user=request.user,
        shipping_address=address,
        total_price=summary["total_price"],
        promo_code=promo_label,
        paid=True,
    )

    items_lines = []
    for item in summary["cart_items"]:
      OrderItem.objects.create(
          order=order,
          game=item["game"],
          price=item["game"].price,
          quantity=item["quantity"],
      )
      items_lines.append(
          f"- {item['game'].title} x{item['quantity']} — ${item['subtotal']}"
      )

    receipt_text = (
        f"Retro Cyber Game Store — Чек до замовлення №{order.id}\n"
        f"Отримувач: {address.full_name}\n"
        f"Email: {address.email}\n"
        f"Телефон: {address.phone}\n\n"
        f"Позиції:\n" + "\n".join(items_lines) + "\n\n"
        f"Сума без знижки: ${summary['subtotal_price']}\n"
        f"Знижка: -${summary['discount_amount']}"
        + (f" ({promo_label})" if promo_label else "")
        + f"\nРазом до сплати: ${order.total_price}\n"
    )

    send_mail(
        subject=f"Чек за замовлення №{order.id} — Game Vault",
        message=receipt_text,
        from_email=None,
        recipient_list=[address.email],
        fail_silently=True,
    )

    request.session["cart"] = {}
    request.session.pop("promo_code", None)
    request.session.pop("promo_error", None)

    return render(request, "store/order_success.html", {"order": order})

  summary["promo_error"] = request.session.pop("promo_error", None)
  return render(request, "store/checkout.html", summary)


# --- АДМИН-ПАНЕЛЬ ---


def admin_panel_view(request):
  if not _has_admin_access(request.user):
    return HttpResponse(
        "⛔ Доступ заборонено: лише для адміністраторів.",
        status=403,
        content_type="text/plain; charset=utf-8",
    )

  disabled_ids = _get_disabled_game_ids(request)
  editing_game = None

  edit_id = request.GET.get("edit")
  if edit_id:
    try:
      editing_game = Game.objects.filter(id=int(edit_id)).first()
    except (TypeError, ValueError):
      editing_game = None

  if request.method == "POST":
    action = request.POST.get("action")

    if action == "add_game":
      title = (request.POST.get("title") or "").strip()
      genre = (request.POST.get("genre") or "").strip()
      release_year_raw = (request.POST.get("release_year") or "").strip()
      price_raw = (request.POST.get("price") or "").strip().replace(",", ".")
      description = (request.POST.get("description") or "").strip()
      block_buy = request.POST.get("block_buy") == "on"
      cover_file = request.FILES.get("cover")

      if title and genre and release_year_raw and price_raw and description:
        try:
          release_year = int(release_year_raw)
          price = Decimal(price_raw)
          game = Game.objects.create(
              title=title,
              genre=genre,
              release_year=release_year,
              price=price,
              description=description,
              cover=cover_file,
          )
          if block_buy:
            disabled_list = list(disabled_ids)
            if game.id not in disabled_list:
              disabled_list.append(game.id)
              request.session["disabled_games"] = disabled_list
          return redirect("admin_panel")
        except (ValueError, InvalidOperation):
          pass

    elif action == "edit_game":
      try:
        game_id = int(request.POST.get("game_id"))
        game = get_object_or_404(Game, id=game_id)

        title = (request.POST.get("title") or "").strip()
        genre = (request.POST.get("genre") or "").strip()
        release_year_raw = (request.POST.get("release_year") or "").strip()
        price_raw = (request.POST.get("price") or "").strip().replace(",", ".")
        description = (request.POST.get("description") or "").strip()
        remove_cover = request.POST.get("remove_cover") == "on"
        cover_file = request.FILES.get("cover")

        if title and genre and release_year_raw and price_raw and description:
          game.title = title
          game.genre = genre
          game.release_year = int(release_year_raw)
          game.price = Decimal(price_raw)
          game.description = description

          if remove_cover and game.cover:
            game.cover.delete(save=False)
            game.cover = None
          elif cover_file:
            if game.cover:
              game.cover.delete(save=False)
            game.cover = cover_file

          game.save()
          return redirect("admin_panel")
      except (TypeError, ValueError, InvalidOperation):
        pass

    elif action == "delete_game":
      try:
        game_id = int(request.POST.get("game_id"))
        game = get_object_or_404(Game, id=game_id)
        if game.cover:
          game.cover.delete(save=False)
        game.delete()

        disabled_list = [gid for gid in disabled_ids if gid != game_id]
        request.session["disabled_games"] = disabled_list
      except (TypeError, ValueError):
        pass
      return redirect("admin_panel")

    elif action == "toggle_buy":
      try:
        game_id = int(request.POST.get("game_id"))
        get_object_or_404(Game, id=game_id)
        disabled_list = list(disabled_ids)
        if game_id in disabled_list:
          disabled_list.remove(game_id)
        else:
          disabled_list.append(game_id)
        request.session["disabled_games"] = disabled_list
      except (TypeError, ValueError):
        pass
      return redirect("admin_panel")

  games = Game.objects.all().order_by("-id")
  return render(
      request,
      "store/admin_panel.html",
      {
          "games": games,
          "disabled_game_ids": _get_disabled_game_ids(request),
          "editing_game": editing_game,
      },
  )