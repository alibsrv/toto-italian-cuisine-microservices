"""Idempotent demo-data loader so the app has something to show on first run.

Creates staff accounts (manager, chef, driver), a customer, menu categories and
items with stock, and delivery drivers. Safe to run repeatedly.
Run automatically on backend startup, or manually: python manage.py seed_all
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from core.models import (
    Category, MenuItem, Driver, Ingredient, RecipeItem, Table,
)
from accounts.models import CustomerProfile

MENU = {
    'Pizza': [
        ('Margherita', 'Tomato, mozzarella, basil', '9.50', 'Tomato, Mozzarella, Basil'),
        ('Diavola', 'Spicy salami, tomato, mozzarella', '11.00', 'Spicy salami, Tomato, Mozzarella, Chilli'),
        ('Quattro Formaggi', 'Four cheeses', '12.50', 'Mozzarella, Gorgonzola, Parmesan, Fontina'),
    ],
    'Pasta': [
        ('Spaghetti Carbonara', 'Egg, pecorino, guanciale', '11.50', 'Egg, Pecorino, Guanciale, Pepper'),
        ('Penne Arrabbiata', 'Tomato, garlic, chilli', '9.00', 'Tomato, Garlic, Chilli, Parsley'),
    ],
    'Drinks': [
        ('Still Water 0.5L', '', '2.00', ''),
        ('Cola 0.33L', '', '2.50', ''),
    ],
}

DRIVERS = [
    ('Giuseppe', '+49 151 0000001', 51.3505, 12.4207),
    ('Francesca', '+49 151 0000002', 51.3402, 12.3990),
]

# username, email, password, role, is_staff, is_superuser
STAFF = [
    ('admin', 'admin@toto.local', 'admin123', 'manager', True, True),
    ('chef', 'chef@toto.local', 'chef1234', 'chef', True, False),
    ('driver', 'driver@toto.local', 'driver1234', 'driver', True, False),
]

# Dining-room tables: (number, seats). A realistic small-restaurant mix.
TABLES = [(1, 2), (2, 2), (3, 2), (4, 4), (5, 4), (6, 4), (7, 6), (8, 8)]

# The kitchen stockpile: (name, unit, quantity, low_stock_threshold).
INGREDIENTS = [
    ('Pizza dough', 'pcs', 60, 10),
    ('Tomato sauce', 'L', 12, 2),
    ('Mozzarella', 'kg', 8, 1.5),
    ('Basil', 'bunch', 10, 2),
    ('Spicy salami', 'kg', 4, 0.8),
    ('Gorgonzola', 'kg', 2, 0.5),
    ('Parmesan', 'kg', 3, 0.5),
    ('Fontina', 'kg', 2, 0.5),
    ('Spaghetti', 'kg', 10, 2),
    ('Penne', 'kg', 10, 2),
    ('Eggs', 'pcs', 90, 18),
    ('Pecorino', 'kg', 2.5, 0.5),
    ('Guanciale', 'kg', 3, 0.6),
    ('Garlic', 'pcs', 40, 10),
    ('Chilli', 'pcs', 30, 8),
    ('Still water 0.5L', 'pcs', 48, 12),
    ('Cola 0.33L', 'pcs', 48, 12),
]

# Per-portion recipes: dish name -> [(ingredient name, amount per portion)].
# These drive the chefs' virtual kitchen ("how many portions can we cook?").
RECIPES = {
    'Margherita': [('Pizza dough', 1), ('Tomato sauce', 0.12),
                   ('Mozzarella', 0.12), ('Basil', 0.1)],
    'Diavola': [('Pizza dough', 1), ('Tomato sauce', 0.12),
                ('Mozzarella', 0.1), ('Spicy salami', 0.08), ('Chilli', 1)],
    'Quattro Formaggi': [('Pizza dough', 1), ('Mozzarella', 0.08),
                         ('Gorgonzola', 0.05), ('Parmesan', 0.05), ('Fontina', 0.05)],
    'Spaghetti Carbonara': [('Spaghetti', 0.12), ('Eggs', 2),
                            ('Pecorino', 0.03), ('Guanciale', 0.05)],
    'Penne Arrabbiata': [('Penne', 0.12), ('Tomato sauce', 0.1),
                         ('Garlic', 2), ('Chilli', 2)],
    'Still Water 0.5L': [('Still water 0.5L', 1)],
    'Cola 0.33L': [('Cola 0.33L', 1)],
}


class Command(BaseCommand):
    help = 'Load demo data: staff accounts, menu with stock, and drivers.'

    def handle(self, *args, **kwargs):
        User = get_user_model()

        for username, email, password, role, is_staff, is_super in STAFF:
            user = User.objects.filter(username=username).first()
            if user is None:
                if is_super:
                    user = User.objects.create_superuser(username, email, password)
                else:
                    user = User.objects.create_user(username, email, password)
                    user.is_staff = is_staff
                user.first_name = username.capitalize()
                user.save()
                self.stdout.write(self.style.SUCCESS(
                    f'Created {role}: {username} / {password}'))
            # Runs for pre-existing users too: databases seeded by an older
            # version may have the user but no profile — without a profile the
            # role falls back to 'customer' and the staff nav never appears.
            CustomerProfile.objects.get_or_create(user=user, defaults={'role': role})

        for cat_name, items in MENU.items():
            category, _ = Category.objects.get_or_create(name=cat_name)
            for name, desc, price, ingredients in items:
                item, created = MenuItem.objects.get_or_create(
                    name=name,
                    defaults={
                        'category': category,
                        'description': desc,
                        'price': Decimal(price),
                        'stock': 25,
                        'ingredients': ingredients,
                    },
                )
                # Backfill: rows created by an older seed predate the
                # ingredients field and would otherwise stay empty forever
                # (which hides the "exclude ingredients" feature in the UI).
                if not created and ingredients and not item.ingredients:
                    item.ingredients = ingredients
                    item.save()

        for name, phone, lat, lng in DRIVERS:
            Driver.objects.get_or_create(
                name=name,
                defaults={'phone': phone, 'lat': lat, 'lng': lng},
            )

        # Dining-room tables for dine-in reservations.
        for number, seats in TABLES:
            Table.objects.get_or_create(number=number, defaults={'seats': seats})

        # Kitchen stockpile + per-dish recipes (the chefs' virtual kitchen).
        for name, unit, quantity, threshold in INGREDIENTS:
            Ingredient.objects.get_or_create(
                name=name,
                defaults={'unit': unit, 'quantity': quantity,
                          'low_stock_threshold': threshold},
            )
        for dish_name, parts in RECIPES.items():
            menu_item = MenuItem.objects.filter(name=dish_name).first()
            if menu_item is None:
                continue
            for ing_name, amount in parts:
                ingredient = Ingredient.objects.filter(name=ing_name).first()
                if ingredient is not None:
                    RecipeItem.objects.get_or_create(
                        menu_item=menu_item, ingredient=ingredient,
                        defaults={'amount': amount},
                    )

        self.stdout.write(self.style.SUCCESS(
            'Seed complete: staff, menu, drivers, tables, and stockpile loaded.'))
