CREATE TABLE IF NOT EXISTS customers (
  customer_id text PRIMARY KEY,
  name text NOT NULL,
  phone_masked text NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
  order_id text PRIMARY KEY,
  customer_id text NOT NULL REFERENCES customers(customer_id),
  product text NOT NULL,
  amount_inr integer NOT NULL,
  status text NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
  ticket_id text PRIMARY KEY,
  customer_id text NOT NULL REFERENCES customers(customer_id),
  order_id text REFERENCES orders(order_id),
  status text NOT NULL,
  subject text NOT NULL
);
