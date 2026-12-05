CREATE DATABASE IF NOT EXISTS campuspulse
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE campuspulse;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(80) NOT NULL,
  email VARCHAR(180) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL,
  roll_no VARCHAR(20) NULL,
  roll_no_key VARCHAR(20) NULL UNIQUE,
  department VARCHAR(80) NULL,
  created_at DATETIME NOT NULL,
  INDEX idx_users_role (role)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS resources (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(80) NOT NULL,
  department VARCHAR(80) NOT NULL,
  lab VARCHAR(120) NOT NULL,
  description VARCHAR(255) NOT NULL,
  maintenance BOOLEAN NOT NULL DEFAULT FALSE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bookings (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  resource_id INT NOT NULL,
  start_at DATETIME NOT NULL,
  end_at DATETIME NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'Reserved',
  verified_at DATETIME NULL,
  created_at DATETIME NOT NULL,
  CONSTRAINT fk_booking_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_booking_resource FOREIGN KEY (resource_id) REFERENCES resources(id),
  INDEX idx_booking_resource_time (resource_id, start_at, end_at),
  INDEX idx_booking_user_start (user_id, start_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS lost_items (
  id INT AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(120) NOT NULL,
  description TEXT NOT NULL,
  category VARCHAR(50) NOT NULL,
  kind VARCHAR(10) NOT NULL,
  location VARCHAR(160) NOT NULL,
  reported_on DATE NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'Unclaimed',
  reporter_id INT NULL,
  CONSTRAINT fk_item_reporter FOREIGN KEY (reporter_id) REFERENCES users(id),
  INDEX idx_items_date (reported_on, id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS claims (
  id INT AUTO_INCREMENT PRIMARY KEY,
  item_id INT NOT NULL,
  claimant_id INT NOT NULL,
  proof TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'Pending',
  decided_at DATETIME NULL,
  CONSTRAINT fk_claim_item FOREIGN KEY (item_id) REFERENCES lost_items(id),
  CONSTRAINT fk_claim_user FOREIGN KEY (claimant_id) REFERENCES users(id),
  INDEX idx_claim_item_status (item_id, status),
  INDEX idx_claimant_status (claimant_id, status)
) ENGINE=InnoDB;
