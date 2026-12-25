CREATE TABLE IF NOT EXISTS menu_items(id TEXT PRIMARY KEY,restaurant TEXT NOT NULL REFERENCES actors(id),name TEXT NOT NULL,unit_price INTEGER NOT NULL CHECK(unit_price>0),available INTEGER NOT NULL DEFAULT 1 CHECK(available IN (0,1)));
CREATE TABLE IF NOT EXISTS order_items(id TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),menu_item_id TEXT NOT NULL REFERENCES menu_items(id),name TEXT NOT NULL,unit_price INTEGER NOT NULL CHECK(unit_price>0),quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 20),UNIQUE(order_id,menu_item_id));
CREATE INDEX IF NOT EXISTS menu_restaurant_available ON menu_items(restaurant,available);
CREATE INDEX IF NOT EXISTS order_items_order ON order_items(order_id);
