"""Django admin of billing, one module per concern: VAT (``tax``), the discounts (``discounts``) and promo codes
(``promo_codes``), the payment records (``payment_records``), ERPlora's invoices with the billing report
(``invoices``), the paying customers (``paying_customers``) and the physical products with their orders
(``products``)."""

# Importing a module registers its admins, in this order.
from billing.admin import tax
from billing.admin import discounts
from billing.admin import promo_codes
from billing.admin import payment_records
from billing.admin import invoices
from billing.admin import paying_customers
# The ``as`` keeps the import on purpose: importing it registers its admins.
from billing.admin import products as products
