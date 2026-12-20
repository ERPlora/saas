// The physical products and their orders (billing/schemas/products.py).

/** `billing.ProductOut`: a product on sale, named in the caller's language; net, VAT excluded, shipping included. */
export interface ProductOut {
  slug: string;
  name: string;
  price_cents: number;
}

/** `billing.ProductListOut`. */
export interface ProductListOut {
  products: ProductOut[];
}

/** `billing.OrderStartIn`: one unit of a product on sale, for a business the account owns. */
export interface OrderStartIn {
  hub_id: string;
  product: string;
}

/** `billing.OrderStartOut`: open the Embedded Checkout with `client_secret`. */
export interface OrderStartOut {
  order_id: string;
  session_id: string;
  client_secret: string;
  publishable_key: string;
}

/** `billing.ShippingDetails`: where an order goes and the phone for its delivery. */
export interface ShippingDetails {
  name: string;
  line1: string;
  line2: string;
  postal_code: string;
  city: string;
  state: string;
  country: string;
  phone: string;
}

/** `billing.OrderListIn`. */
export interface OrderListIn {
  hub_id: string;
  limit?: number;
  offset?: number;
}

/** `billing.OrderOut`: a paid or shipped order. */
export interface OrderOut {
  id: string;
  product: ProductOut;
  status: 'paid' | 'shipped';
  net_cents: number;
  paid_at: string | null;
  shipped_at: string | null;
  tracking: string;
  shipping: ShippingDetails;
}

/** `billing.OrderListOut`: newest first. */
export interface OrderListOut {
  rows: OrderOut[];
  total: number;
  limit: number;
  offset: number;
}

declare module '@erplora/ui/sdk' {
  interface Operations {
    'billing.product.list': { input: Record<string, never> | undefined; output: ProductListOut };
    'billing.order.start': { input: OrderStartIn; output: OrderStartOut };
    'billing.order.list': { input: OrderListIn; output: OrderListOut };
  }
}
