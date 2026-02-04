# SmartWaste Management System

## Overview
SmartWaste is a Django-based web application designed to streamline waste management processes. It connects citizens, drivers, and administrators to facilitate efficient waste pickup, bin management, and payment processing.

## Features

### 1. User Roles & Management
*   **Citizens**: Can request waste pickups, manage their household bins, and make payments.
*   **Drivers**: Are assigned to pickup requests and handle the collection process.
*   **Admins**: Oversee the entire system, manage users, and monitor operations.

### 2. Waste Pickup Requests
*   Citizens can schedule pickups for specific dates and waste types.
*   Status tracking: `Requested` -> `Assigned` -> `Collected` (or `Cancelled`).
*   Location tracking with detailed address fields (House No, Street, Locality, City) and coordinates.

### 3. Bin Management
*   Track different types of bins: Household, Recyclable, Organic.
*   Unique identifiers for each bin.
*   Capacity tracking.

### 4. Payments
*   Integrated payment tracking for waste collection services.
*   Supports multiple methods: Online, Cash, UPI.
*   Transaction history tracking.

### 5. Authentication & Security
*   Secure user registration and login.
*   Role-based access control.
*   Password reset functionality via Gmail SMTP.

## Tech Stack
*   **Backend**: Django (Python)
*   **Database**: SQLite (Development)
*   **Frontend**: Django Templates (HTML/CSS)

## Setup Instructions

1.  **Clone the repository**:
    ```bash
    git clone <repository_url>
    ```

2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Environment Variables**:
    Create a `.env` file or set the following environment variables for email functionality:
    *   `EMAIL_HOST_USER`
    *   `EMAIL_HOST_PASSWORD`

4.  **Run Migrations**:
    ```bash
    python manage.py migrate
    ```

5.  **Start Server**:
    ```bash
    python manage.py runserver
    ```
