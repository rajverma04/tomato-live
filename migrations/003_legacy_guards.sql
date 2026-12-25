UPDATE orders SET status='READY' WHERE status='UNASSIGNED';
CREATE TRIGGER IF NOT EXISTS legacy_actor_insert_guard BEFORE INSERT ON actors BEGIN
 SELECT CASE WHEN NEW.role NOT IN ('customer','restaurant','rider','admin') OR NEW.capacity<0 OR NEW.active<0 OR NEW.active>NEW.capacity THEN RAISE(ABORT,'invalid actor') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_actor_update_guard BEFORE UPDATE ON actors BEGIN
 SELECT CASE WHEN NEW.role NOT IN ('customer','restaurant','rider','admin') OR NEW.capacity<0 OR NEW.active<0 OR NEW.active>NEW.capacity THEN RAISE(ABORT,'invalid actor') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_order_insert_guard BEFORE INSERT ON orders BEGIN
 SELECT CASE WHEN NEW.status NOT IN ('PLACED','ACCEPTED','READY','PICKED_UP','DELIVERED','CANCELLED') THEN RAISE(ABORT,'invalid order status') END;
 SELECT CASE WHEN NEW.payment NOT IN ('PENDING','PAID') THEN RAISE(ABORT,'invalid payment status') END;
 SELECT CASE WHEN NEW.total<0 OR NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid order values') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.customer AND role='customer') THEN RAISE(ABORT,'invalid customer') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.restaurant AND role='restaurant') THEN RAISE(ABORT,'invalid restaurant') END;
 SELECT CASE WHEN NEW.rider IS NOT NULL AND NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_order_update_guard BEFORE UPDATE ON orders BEGIN
 SELECT CASE WHEN NEW.status NOT IN ('PLACED','ACCEPTED','READY','PICKED_UP','DELIVERED','CANCELLED') THEN RAISE(ABORT,'invalid order status') END;
 SELECT CASE WHEN NEW.payment NOT IN ('PENDING','PAID') THEN RAISE(ABORT,'invalid payment status') END;
 SELECT CASE WHEN NEW.total<0 OR NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid order values') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.customer AND role='customer') THEN RAISE(ABORT,'invalid customer') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.restaurant AND role='restaurant') THEN RAISE(ABORT,'invalid restaurant') END;
 SELECT CASE WHEN NEW.rider IS NOT NULL AND NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_offer_guard BEFORE INSERT ON offers BEGIN
 SELECT CASE WHEN NEW.state NOT IN ('PENDING','ACCEPTED','EXPIRED') THEN RAISE(ABORT,'invalid offer state') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) OR NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid offer relationship') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_location_guard BEFORE INSERT ON locations BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider location') END;
 SELECT CASE WHEN NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid coordinates') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_location_update_guard BEFORE UPDATE ON locations BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider location') END;
 SELECT CASE WHEN NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid coordinates') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_payment_guard BEFORE INSERT ON payments BEGIN
 SELECT CASE WHEN NEW.amount<0 OR NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) THEN RAISE(ABORT,'invalid payment event') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_job_guard BEFORE INSERT ON jobs BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) THEN RAISE(ABORT,'invalid dispatch job') END;
END;
CREATE TRIGGER IF NOT EXISTS legacy_tracking_guard BEFORE INSERT ON tracking_events BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) THEN RAISE(ABORT,'invalid tracking order') END;
END;
