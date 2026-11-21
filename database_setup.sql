-- Synthetic SupplyShield starter database. Replace sample rows with validated data.
CREATE DATABASE IF NOT EXISTS supplyshield;
USE supplyshield;
-- Non-destructive setup: existing tables and user data are not dropped.
CREATE TABLE IF NOT EXISTS suppliers (
 supplier_id VARCHAR(10) PRIMARY KEY, supplier_name VARCHAR(100) NOT NULL,
 supplier_region VARCHAR(50) NOT NULL, supplier_category VARCHAR(50) NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
 product_id VARCHAR(10) PRIMARY KEY, product_name VARCHAR(100) NOT NULL,
 category VARCHAR(50) NOT NULL, unit_cost DECIMAL(12,2) NOT NULL
);
CREATE TABLE IF NOT EXISTS purchase_orders (
 order_id VARCHAR(20) PRIMARY KEY, supplier_id VARCHAR(10) NOT NULL,
 product_id VARCHAR(10) NOT NULL, order_date DATE NOT NULL,
 expected_delivery_date DATE NOT NULL, actual_delivery_date DATE NULL,
 quantity INT NOT NULL, unit_cost DECIMAL(12,2) NOT NULL,
 order_status VARCHAR(20) NOT NULL,
 FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
 FOREIGN KEY (product_id) REFERENCES products(product_id),
 CHECK (quantity > 0), CHECK (unit_cost >= 0),
 CHECK (order_status IN ('Pending','In Transit','Delivered','Cancelled'))
);
CREATE TABLE IF NOT EXISTS inventory (
 product_id VARCHAR(10) PRIMARY KEY, stock_on_hand INT NOT NULL,
 average_daily_demand DECIMAL(10,2) NOT NULL, reorder_point INT NOT NULL,
 last_updated DATE NOT NULL,
 FOREIGN KEY (product_id) REFERENCES products(product_id),
 CHECK (stock_on_hand >= 0), CHECK (average_daily_demand >= 0),
 CHECK (reorder_point >= 0)
);
INSERT IGNORE INTO suppliers VALUES
('S001','BlueRiver Materials','East','Raw Materials'),
('S002','Evergreen Packaging','South','Packaging'),
('S003','MetroParts Ltd','West','Electronics'),
('S004','Northstar Components','North','Electronics');
INSERT IGNORE INTO products VALUES
('P001','Shipping Carton','Packaging',35.00),
('P002','Aluminium Frame','Raw Materials',650.00),
('P003','Power Adapter','Electronics',480.00),
('P004','Laptop Mainboard','Electronics',3200.00);
INSERT IGNORE INTO purchase_orders VALUES
('PO1001','S004','P001','2026-01-02','2026-01-06','2026-01-06',900,35.00,'Delivered'),
('PO1002','S002','P002','2026-01-04','2026-01-14','2026-01-16',180,650.00,'Delivered'),
('PO1003','S003','P003','2026-01-08','2026-01-16','2026-01-19',120,480.00,'Delivered'),
('PO1004','S001','P004','2026-01-10','2026-01-22','2026-01-21',35,3200.00,'Delivered'),
('PO1005','S004','P001','2026-02-01','2026-02-05','2026-02-05',700,35.00,'Delivered'),
('PO1006','S002','P002','2026-02-03','2026-02-13','2026-02-17',220,650.00,'Delivered'),
('PO1007','S003','P003','2026-02-07','2026-02-15','2026-02-15',90,480.00,'Delivered'),
('PO1008','S001','P004','2026-02-10','2026-02-22',NULL,40,3200.00,'In Transit'),
('PO1009','S004','P001','2026-02-15','2026-02-19',NULL,600,35.00,'Pending'),
('PO1010','S002','P002','2026-02-18','2026-02-28',NULL,160,650.00,'Pending');
INSERT IGNORE INTO inventory VALUES
('P001',900,150.00,700,'2026-02-20'),
('P002',180,30.00,150,'2026-02-20'),
('P003',42,12.00,50,'2026-02-20'),
('P004',35,10.00,40,'2026-02-20');
