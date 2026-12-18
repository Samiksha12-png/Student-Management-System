-- Run this SQL in your cloud MySQL database (e.g., TiDB Cloud)
-- before using the live web application.

CREATE DATABASE IF NOT EXISTS student_management;
USE student_management;

CREATE TABLE IF NOT EXISTS students (
    id INT NOT NULL AUTO_INCREMENT,
    owner_id VARCHAR(64) NOT NULL DEFAULT '',
    name VARCHAR(100) DEFAULT NULL,
    roll_no VARCHAR(20) DEFAULT NULL,
    branch VARCHAR(50) DEFAULT NULL,
    email VARCHAR(100) DEFAULT NULL,
    phone VARCHAR(15) DEFAULT NULL,
    PRIMARY KEY (id),
    INDEX idx_students_owner_id (owner_id)
);
