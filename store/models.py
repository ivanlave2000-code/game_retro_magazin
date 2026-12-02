from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


# 1. Кастомный пользователь с gamer_tag
class CustomUser(AbstractUser):
  gamer_tag = models.CharField(
      max_length=50, blank=True, null=True, verbose_name="Gamer Tag"
  )

  def __str__(self):
    return self.username


# 2. Профиль пользователя
class UserProfile(models.Model):
  user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
  bio = models.TextField(blank=True, null=True, verbose_name="Біографія")
  avatar = models.ImageField(
      upload_to="avatars/", blank=True, null=True, verbose_name="Аватарка"
  )
  favorite_platform = models.CharField(
      max_length=100, blank=True, null=True, verbose_name="Улюблена платформа"
  )

  def __str__(self):
    return f"Профіль {self.user.username}"


# 3. Каталог игр
class Game(models.Model):
  title = models.CharField(max_length=200, verbose_name="Назва гри")
  description = models.TextField(verbose_name="Опис")
  price = models.DecimalField(
      max_digits=10, decimal_places=2, verbose_name="Ціна"
  )
  genre = models.CharField(
      max_length=100, blank=True, null=True, verbose_name="Жанр"
  )
  release_year = models.IntegerField(
      blank=True, null=True, verbose_name="Рік випуску"
  )
  cover = models.ImageField(
      upload_to="game_covers/",
      blank=True,
      null=True,
      verbose_name="Постер / обкладинка",
  )
  created_at = models.DateTimeField(
      auto_now_add=True, verbose_name="Дата додавання"
  )

  def __str__(self):
    return self.title


# 4. Адрес доставки
class ShippingAddress(models.Model):
  user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
  full_name = models.CharField(
      max_length=150, verbose_name="Повне ім'я отримувача"
  )
  email = models.EmailField(verbose_name="Електронна пошта")
  phone = models.CharField(max_length=20, verbose_name="Телефон")

  def __str__(self):
    return f"Чек для {self.full_name} ({self.email})"


# 5. Заказ
class Order(models.Model):
  user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
  shipping_address = models.ForeignKey(
      ShippingAddress, on_delete=models.SET_NULL, null=True
  )
  total_price = models.DecimalField(
      max_digits=10, decimal_places=2, verbose_name="Загальна сума"
  )
  promo_code = models.CharField(
      max_length=30,
      blank=True,
      null=True,
      verbose_name="Застосований промокод",
  )
  created_at = models.DateTimeField(
      auto_now_add=True, verbose_name="Дата замовлення"
  )
  paid = models.BooleanField(default=False, verbose_name="Оплачено")

  def __str__(self):
    return f"Замовлення №{self.id} від {self.user.username}"


# 6. Позиции внутри заказа
class OrderItem(models.Model):
  order = models.ForeignKey(
      Order, related_name="items", on_delete=models.CASCADE
  )
  game = models.ForeignKey(Game, on_delete=models.CASCADE)
  price = models.DecimalField(
      max_digits=10, decimal_places=2, verbose_name="Ціна"
  )
  quantity = models.PositiveIntegerField(default=1, verbose_name="Кількість")

  def __str__(self):
    return f"{self.quantity}x {self.game.title} в замовленні №{self.order.id}"


# 7. Промокоды со скидкой
class PromoCode(models.Model):
  code = models.CharField(
      max_length=30, unique=True, verbose_name="Промокод"
  )
  discount_percent = models.PositiveIntegerField(
      validators=[MinValueValidator(1), MaxValueValidator(90)],
      verbose_name="Знижка (%)",
  )
  active = models.BooleanField(default=True, verbose_name="Активний")

  def __str__(self):
    return f"{self.code} (-{self.discount_percent}%)"


# 8. Отзывы
class Review(models.Model):
  RATING_CHOICES = [
      (5, "★★★★★ (5/5)"),
      (4, "★★★★☆ (4/5)"),
      (3, "★★★☆☆ (3/5)"),
      (2, "★★☆☆☆ (2/5)"),
      (1, "★☆☆☆☆ (1/5)"),
  ]

  game = models.ForeignKey(
      Game,
      on_delete=models.CASCADE,
      related_name="reviews",
      verbose_name="Гра",
  )
  user = models.ForeignKey(
      CustomUser,
      on_delete=models.CASCADE,
      related_name="reviews",
      verbose_name="Користувач",
  )
  rating = models.PositiveSmallIntegerField(
      choices=RATING_CHOICES, default=5, verbose_name="Оцінка"
  )
  comment = models.TextField(max_length=1000, verbose_name="Текст відгуку")
  created_at = models.DateTimeField(
      auto_now_add=True, verbose_name="Дата створення"
  )

  class Meta:
    ordering = ["-created_at"]
    unique_together = ("game", "user")
    verbose_name = "Відгук"
    verbose_name_plural = "Відгуки"

  def __str__(self):
    return f"{self.user.username} -> {self.game.title} ({self.rating}/5)"