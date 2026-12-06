# Telegram Booking Bot (aiogram 3 + Excel CRM)

An asynchronous Telegram appointment and booking bot built with **Python**, **aiogram 3.x**, and **openpyxl**. Designed for service providers, consultants, and small teams to automate client bookings, manage statuses, prevent double-booking, and keep a styled Excel log.

## Key Features

- **Guided Booking Flow:** Step-by-step booking (`Service` → `Time Slot` → `Name` → `Contact`) using both a persistent reply keyboard and inline menus.
- **Double-Booking Protection:** Automatically marks active/confirmed time slots as booked and frees them when a booking is cancelled or declined.
- **Self-Service Rescheduling & Cancellation:** Clients can review their bookings, move to another available slot, or cancel an appointment.
- **Input Validation & `/cancel` Command:** Blocks non-text inputs (photos, stickers, voice, files) during text steps and provides `/cancel` to reset the current state and open booking statuses.
- **Admin Workflow & Status Filters:** Instant notifications to the admin with `Accept`, `Message client`, and `Decline` buttons, direct messaging to clients, and status filtering (`All`, `Pending`, `Confirmed`, `Rescheduled`, `Declined`, `Cancelled`).
- **Formatted Excel Persistence (`bookings.xlsx`):** Automatically records and updates bookings with color-coded statuses, frozen header rows, and adjusted column widths.

## Tech Stack

- **Python 3.10+**
- **aiogram 3.x** (Router, FSMContext, StatesGroup, ReplyKeyboardMarkup, InlineKeyboardMarkup)
- **openpyxl** (workbook creation, styling, status updates)
- **python-dotenv** (environment configuration)

## Project Structure

```text
├── bot.py            # Bot handlers, FSM states, user & admin keyboards
├── storage.py        # Excel storage layer and slot availability logic
├── requirements.txt  # Python dependencies
├── .env.example      # Environment variables template
└── .gitignore        # Ignored files (.env, cache, virtual environments)


Clone the repo and enter the project folder:
git clone [https://github.com/149agoniaPonchikov/telegram-booking-bot.git](https://github.com/149agoniaPonchikov/telegram-booking-bot.git)
cd telegram-booking-bot
Install the packages:
pip install -r requirements.txt
Create .env from .env.example and add your bot token and admin Telegram ID:
BOT_TOKEN=your_bot_token_here
ADMIN_ID=your_telegram_id_here
Start the bot:
python bot.py
