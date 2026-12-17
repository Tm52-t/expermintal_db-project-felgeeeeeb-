-- =============================================================================
-- Zanussi Lite - E-Commerce Order Processing System (Compact 8-Table 3NF/BCNF)
-- Compatibility: MySQL 8.0+ & MariaDB 10.5+ (InnoDB, utf8mb4_unicode_ci)
-- =============================================================================

DROP DATABASE IF EXISTS zanussi_lite;
CREATE DATABASE zanussi_lite CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE zanussi_lite;

CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    address VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'customer',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_users_role CHECK (role IN ('customer', 'admin'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE suppliers (
    supplier_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(140) NOT NULL UNIQUE,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    category VARCHAR(80) NOT NULL,
    supplier_id INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    stock INT NOT NULL DEFAULT 0,
    reorder_level INT NOT NULL DEFAULT 5,
    description TEXT NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_prod_sup FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_prod_price CHECK (price > 0),
    CONSTRAINT chk_prod_stock CHECK (stock >= 0),
    CONSTRAINT chk_prod_reorder CHECK (reorder_level >= 0),
    CONSTRAINT chk_prod_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE supplier_orders (
    supplier_order_id INT AUTO_INCREMENT PRIMARY KEY,
    supplier_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    ordered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    received_at DATETIME NULL,
    CONSTRAINT fk_so_sup FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_so_prod FOREIGN KEY (product_id) REFERENCES products (product_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_so_qty CHECK (quantity > 0),
    CONSTRAINT chk_so_status CHECK (status IN ('pending', 'received')),
    CONSTRAINT chk_so_dates CHECK ((status = 'received' AND received_at IS NOT NULL) OR (status = 'pending' AND received_at IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE promo_codes (
    promo_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    discount_type VARCHAR(20) NOT NULL,
    discount_value DECIMAL(10, 2) NOT NULL,
    min_order DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    max_uses INT NULL,
    expires_at DATETIME NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT chk_promo_type CHECK (discount_type IN ('percent', 'fixed')),
    CONSTRAINT chk_promo_val CHECK (discount_value > 0),
    CONSTRAINT chk_promo_pct CHECK (discount_type <> 'percent' OR discount_value <= 100.00),
    CONSTRAINT chk_promo_min CHECK (min_order >= 0),
    CONSTRAINT chk_promo_uses CHECK (max_uses IS NULL OR max_uses > 0),
    CONSTRAINT chk_promo_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE cart_items (
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    PRIMARY KEY (user_id, product_id),
    CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_cart_prod FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE,
    CONSTRAINT chk_cart_qty CHECK (quantity > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    promo_id INT NULL,
    shipping_address VARCHAR(255) NOT NULL,
    payment_method VARCHAR(30) NOT NULL,
    discount_amount DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    status VARCHAR(20) NOT NULL DEFAULT 'confirmed',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ord_user FOREIGN KEY (user_id) REFERENCES users (user_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_ord_promo FOREIGN KEY (promo_id) REFERENCES promo_codes (promo_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_ord_pay CHECK (payment_method IN ('Credit Card', 'Cash on Delivery', 'InstaPay', 'Vodafone Cash')),
    CONSTRAINT chk_ord_disc CHECK (discount_amount >= 0),
    CONSTRAINT chk_ord_status CHECK (status IN ('confirmed', 'shipped', 'delivered', 'cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE order_items (
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_oi_ord FOREIGN KEY (order_id) REFERENCES orders (order_id) ON DELETE CASCADE,
    CONSTRAINT fk_oi_prod FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE RESTRICT,
    CONSTRAINT chk_oi_qty CHECK (quantity > 0),
    CONSTRAINT chk_oi_price CHECK (unit_price > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- TRIGGERS (Database-level stock, promo & supplier order integrity)
-- =============================================================================
DELIMITER $$

CREATE TRIGGER trg_cart_ins BEFORE INSERT ON cart_items FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    DECLARE v_active TINYINT(1);
    SELECT stock, is_active INTO v_stock, v_active FROM products WHERE product_id = NEW.product_id;
    IF v_active = 0 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Product is inactive.'; END IF;
    IF NEW.quantity > v_stock THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Quantity exceeds available stock.'; END IF;
END$$

CREATE TRIGGER trg_cart_upd BEFORE UPDATE ON cart_items FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    DECLARE v_active TINYINT(1);
    SELECT stock, is_active INTO v_stock, v_active FROM products WHERE product_id = NEW.product_id;
    IF v_active = 0 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Product is inactive.'; END IF;
    IF NEW.quantity > v_stock THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Quantity exceeds available stock.'; END IF;
END$$

CREATE TRIGGER trg_order_promo BEFORE INSERT ON orders FOR EACH ROW
BEGIN
    DECLARE v_active TINYINT(1);
    DECLARE v_exp DATETIME;
    DECLARE v_max INT;
    DECLARE v_used INT DEFAULT 0;
    IF NEW.promo_id IS NULL AND NEW.discount_amount > 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Discount requires a valid promo code.';
    END IF;
    IF NEW.promo_id IS NOT NULL THEN
        SELECT is_active, expires_at, max_uses INTO v_active, v_exp, v_max FROM promo_codes WHERE promo_id = NEW.promo_id;
        IF v_active = 0 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Promo code is inactive.'; END IF;
        IF COALESCE(NEW.created_at, CURRENT_TIMESTAMP) > v_exp THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Promo code has expired.'; END IF;
        IF v_max IS NOT NULL THEN
            SELECT COUNT(*) INTO v_used FROM orders WHERE promo_id = NEW.promo_id AND status <> 'cancelled';
            IF v_used >= v_max THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Promo code usage limit reached.'; END IF;
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_order_item_chk BEFORE INSERT ON order_items FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    SELECT stock INTO v_stock FROM products WHERE product_id = NEW.product_id;
    IF v_stock < NEW.quantity THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Insufficient stock for order item.'; END IF;
END$$

CREATE TRIGGER trg_order_item_deduct AFTER INSERT ON order_items FOR EACH ROW
BEGIN
    UPDATE products SET stock = stock - NEW.quantity WHERE product_id = NEW.product_id;
END$$

CREATE TRIGGER trg_supplier_chk BEFORE INSERT ON supplier_orders FOR EACH ROW
BEGIN
    DECLARE v_sup INT;
    SELECT supplier_id INTO v_sup FROM products WHERE product_id = NEW.product_id;
    IF v_sup <> NEW.supplier_id THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Product does not belong to supplier.'; END IF;
END$$

CREATE TRIGGER trg_supplier_before_upd BEFORE UPDATE ON supplier_orders FOR EACH ROW
BEGIN
    IF OLD.status = 'received' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Supplier order already received.'; END IF;
    IF NEW.status = 'received' AND NEW.received_at IS NULL THEN SET NEW.received_at = CURRENT_TIMESTAMP; END IF;
END$$

CREATE TRIGGER trg_supplier_receive AFTER UPDATE ON supplier_orders FOR EACH ROW
BEGIN
    IF OLD.status = 'pending' AND NEW.status = 'received' THEN
        UPDATE products SET stock = stock + NEW.quantity WHERE product_id = NEW.product_id;
    END IF;
END$$

DELIMITER ;
