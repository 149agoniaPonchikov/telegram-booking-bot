import asyncio
import os
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from dotenv import load_dotenv

from storage import (
    STATUS_CANCELLED,
    STATUS_CONFIRMED,
    STATUS_DECLINED,
    STATUS_PENDING,
    STATUS_RESCHEDULED,
    cancel_booking,
    create_booking,
    get_all_bookings,
    get_booking_by_id,
    get_booked_slots,
    get_user_bookings,
    set_booking_status,
    update_booking_slot,
)

load_dotenv()
BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])

router = Router()

TIME_SLOTS = [
    "Tomorrow, 11:00",
    "Tomorrow, 15:00",
    "In 2 days, 13:00",
    "In 2 days, 17:00",
]

ADMIN_FILTERS = [
    ("All", "ALL"),
    ("Pending", STATUS_PENDING),
    ("Confirmed", STATUS_CONFIRMED),
    ("Rescheduled", STATUS_RESCHEDULED),
    ("Declined", STATUS_DECLINED),
    ("Cancelled", STATUS_CANCELLED),
]

BTN_BOOK = "📅 Book a session"
BTN_MY_BOOKINGS = "📋 My bookings"
BTN_MENU = "🏠 Main Menu"
BTN_SERVICES = "🛠 Services"
BTN_SLOTS = "🕒 Time slots"
BTN_HELP = "❓ Help"
BTN_ADMIN_ALL = "🗂 All bookings"
BTN_EXPORT_INFO = "📊 Export Info"


class BookingForm(StatesGroup):
    service = State()
    slot = State()
    name = State()
    phone = State()
    reschedule_slot = State()
    admin_reply = State()


def bottom_menu_keyboard(user_id: int) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text=BTN_BOOK), KeyboardButton(text=BTN_MY_BOOKINGS), KeyboardButton(text=BTN_MENU)],
        [KeyboardButton(text=BTN_SERVICES), KeyboardButton(text=BTN_SLOTS), KeyboardButton(text=BTN_HELP)],
    ]
    if user_id == ADMIN_ID:
        rows.append([KeyboardButton(text=BTN_ADMIN_ALL), KeyboardButton(text=BTN_EXPORT_INFO)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def main_menu_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📅 Book a session", callback_data="menu:book")],
            [InlineKeyboardButton(text="📋 My bookings", callback_data="menu:my_bookings")],
        ]
    )


def menu_only_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")],
        ]
    )


def services_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Consultation (30 min)", callback_data="srv:Consultation (30 min)")],
            [InlineKeyboardButton(text="Technical Audit", callback_data="srv:Technical Audit")],
            [InlineKeyboardButton(text="Custom Automation Call", callback_data="srv:Custom Automation Call")],
            [InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")],
        ]
    )


def slots_inline_keyboard(prefix: str = "slot", exclude_booking_id: str | None = None) -> InlineKeyboardMarkup:
    booked = get_booked_slots(exclude_booking_id=exclude_booking_id)
    rows = []
    for slot in TIME_SLOTS:
        if slot in booked:
            rows.append([InlineKeyboardButton(text=f"🔒 {slot} (Booked)", callback_data="slot_taken")])
        else:
            rows.append([InlineKeyboardButton(text=f"✅ {slot}", callback_data=f"{prefix}:{slot}")])
    rows.append([InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def booking_actions_inline_keyboard(booking_id: str, is_closed: bool) -> InlineKeyboardMarkup:
    rows = []
    if not is_closed:
        rows.append([
            InlineKeyboardButton(text="🕒 Change date", callback_data=f"resched:{booking_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"cancel_ask:{booking_id}"),
        ])
    rows.append([InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_cancel_inline_keyboard(booking_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Yes, cancel", callback_data=f"cancel_yes:{booking_id}"),
                InlineKeyboardButton(text="↩️ Back", callback_data="menu:my_bookings"),
            ],
            [InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")],
        ]
    )


def admin_booking_inline_keyboard(booking_id: str, include_list_back: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="✅ Accept", callback_data=f"adm_acc:{booking_id}"),
            InlineKeyboardButton(text="💬 Message client", callback_data=f"adm_msg:{booking_id}"),
            InlineKeyboardButton(text="❌ Decline", callback_data=f"adm_dec:{booking_id}"),
        ]
    ]
    if include_list_back:
        rows.append([InlineKeyboardButton(text="🗂 Back to All Bookings", callback_data="adm_list:ALL")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_filter_keyboard(active_key: str = "ALL") -> list[list[InlineKeyboardButton]]:
    row1 = []
    row2 = []
    for idx, (label, key) in enumerate(ADMIN_FILTERS):
        text = f"• {label} •" if key == active_key else label
        btn = InlineKeyboardButton(text=text, callback_data=f"adm_flt:{idx}")
        if idx < 3:
            row1.append(btn)
        else:
            row2.append(btn)
    return [row1, row2]


def admin_cancel_reply_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✖ Cancel message", callback_data="adm_cancel_msg")]
        ]
    )


def format_admin_booking_card(header: str, booking: dict) -> str:
    tg_user = booking.get("username") or "-"
    return (
        f"<b>{header}</b>\n"
        f"• ID: <code>{booking['booking_id']}</code>\n"
        f"• Status: {booking['status']}\n"
        f"• Name: {booking['client_name']}\n"
        f"• Contact: {booking['phone']}\n"
        f"• Service: {booking['service']}\n"
        f"• Time: {booking['slot']}\n"
        f"• Telegram: {tg_user} (ID: <code>{booking['user_id']}</code>)"
    )


async def send_main_menu(message: Message, state: FSMContext, user_id: int | None = None) -> None:
    await state.clear()
    uid = user_id or message.from_user.id
    await message.answer(
        "<b>Main Menu</b>\nChoose an action from the menu below:",
        parse_mode="HTML",
        reply_markup=bottom_menu_keyboard(uid),
    )


async def send_status_menu_after_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    uid = message.from_user.id
    bookings = get_user_bookings(uid)

    if not bookings:
        await message.answer(
            "<b>Step cancelled.</b>\nYou have no active or past bookings yet.",
            parse_mode="HTML",
            reply_markup=bottom_menu_keyboard(uid),
        )
        return

    lines = ["<b>Step cancelled — Booking Status Menu</b>", "Select a booking to cancel or reschedule:"]
    buttons = []
    for item in bookings[-10:]:
        lines.append(f"• <code>{item['booking_id']}</code> — {item['status']} ({item['slot']})")
        buttons.append([InlineKeyboardButton(text=f"{item['status']} | {item['booking_id']}", callback_data=f"view:{item['booking_id']}")])

    buttons.append([InlineKeyboardButton(text="📅 Book a session", callback_data="menu:book")])
    buttons.append([InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")])

    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


async def open_booking_flow(message: Message, state: FSMContext, edit_existing: bool = False) -> None:
    await state.clear()
    text = "Select a service to book a session:"
    if edit_existing:
        await message.edit_text(text, reply_markup=services_inline_keyboard())
    else:
        await message.answer(text, reply_markup=services_inline_keyboard())
    await state.set_state(BookingForm.service)


async def open_my_bookings(message: Message, state: FSMContext, user_id: int, edit_existing: bool = False) -> None:
    await state.clear()
    bookings = get_user_bookings(user_id)

    if not bookings:
        text = "You have no bookings yet."
        if edit_existing:
            await message.edit_text(text, reply_markup=main_menu_inline_keyboard())
        else:
            await message.answer(text, reply_markup=bottom_menu_keyboard(user_id))
        return

    buttons = []
    for item in bookings[-10:]:
        label = f"{item['status']} | {item['booking_id']} — {item['slot']}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"view:{item['booking_id']}")])
    buttons.append([InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")])

    text = "<b>Your bookings</b> (select one to change date or cancel):"
    markup = InlineKeyboardMarkup(inline_keyboard=buttons)
    if edit_existing:
        await message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    else:
        await message.answer(text, parse_mode="HTML", reply_markup=markup)


async def open_admin_bookings_list(message: Message, state: FSMContext, filter_idx: int = 0, edit_existing: bool = False) -> None:
    await state.clear()
    safe_idx = filter_idx if 0 <= filter_idx < len(ADMIN_FILTERS) else 0
    label, status_key = ADMIN_FILTERS[safe_idx]
    items = get_all_bookings(status_filter=status_key)

    header = f"<b>Admin Bookings — {label}</b> (total: {len(items)})"
    if not items:
        body = f"{header}\n\nNo bookings found for this filter."
    else:
        lines = [header, ""]
        for item in items[-15:]:
            lines.append(
                f"• <code>{item['booking_id']}</code> | {item['status']} | {item['slot']} | {item['client_name']}"
            )
        body = "\n".join(lines)

    rows = admin_filter_keyboard(active_key=status_key)
    for item in items[-10:]:
        rows.append([
            InlineKeyboardButton(
                text=f"{item['status']} | {item['booking_id']} — {item['client_name']}",
                callback_data=f"adm_open:{item['booking_id']}",
            )
        ])
    rows.append([InlineKeyboardButton(text="🏠 Menu", callback_data="menu:home")])
    markup = InlineKeyboardMarkup(inline_keyboard=rows)

    if edit_existing:
        await message.edit_text(body, parse_mode="HTML", reply_markup=markup)
    else:
        await message.answer(body, parse_mode="HTML", reply_markup=markup)


@router.message(CommandStart())
@router.message(Command("menu"))
@router.message(F.text == BTN_MENU)
async def cmd_start(message: Message, state: FSMContext) -> None:
    await send_main_menu(message, state)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await send_status_menu_after_cancel(message, state)


@router.message(F.text == BTN_BOOK)
async def kb_book(message: Message, state: FSMContext) -> None:
    await open_booking_flow(message, state, edit_existing=False)


@router.message(F.text == BTN_MY_BOOKINGS)
async def kb_my_bookings(message: Message, state: FSMContext) -> None:
    await open_my_bookings(message, state, message.from_user.id, edit_existing=False)


@router.message(F.text == BTN_SERVICES)
async def kb_services(message: Message, state: FSMContext) -> None:
    await open_booking_flow(message, state, edit_existing=False)


@router.message(F.text == BTN_SLOTS)
async def kb_slots(message: Message) -> None:
    booked = get_booked_slots()
    lines = ["<b>Time slots availability:</b>"]
    for s in TIME_SLOTS:
        if s in booked:
            lines.append(f"• 🔒 {s} — <i>Booked</i>")
        else:
            lines.append(f"• ✅ {s} — <i>Available</i>")
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=bottom_menu_keyboard(message.from_user.id),
    )


@router.message(F.text == BTN_HELP)
async def kb_help(message: Message) -> None:
    await message.answer(
        "<b>Booking Guide</b>\n"
        "• Use <b>📅 Book a session</b> to create a new reservation.\n"
        "• Use <b>📋 My bookings</b> to reschedule or cancel your booking.\n"
        "• Send <b>/cancel</b> anytime to reset the current step and open booking statuses.\n"
        "• Use <b>🏠 Main Menu</b> to return to the main menu.",
        parse_mode="HTML",
        reply_markup=bottom_menu_keyboard(message.from_user.id),
    )


@router.message(F.text == BTN_ADMIN_ALL)
async def kb_admin_all(message: Message, state: FSMContext) -> None:
    if message.from_user.id != ADMIN_ID:
        return
    await open_admin_bookings_list(message, state, filter_idx=0, edit_existing=False)


@router.message(F.text == BTN_EXPORT_INFO)
async def kb_export_info(message: Message) -> None:
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(
        "All bookings and status changes are saved automatically to <code>bookings.xlsx</code> in the bot folder.",
        parse_mode="HTML",
        reply_markup=bottom_menu_keyboard(ADMIN_ID),
    )


@router.callback_query(F.data == "menu:home")
async def cb_home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "<b>Main Menu</b>\nChoose an option below:",
        parse_mode="HTML",
        reply_markup=main_menu_inline_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:book")
async def cb_start_booking(callback: CallbackQuery, state: FSMContext) -> None:
    await open_booking_flow(callback.message, state, edit_existing=True)
    await callback.answer()


@router.callback_query(F.data == "slot_taken")
async def cb_slot_taken(callback: CallbackQuery) -> None:
    await callback.answer("This time slot is already booked. Please choose an available slot.", show_alert=True)


@router.callback_query(BookingForm.service, F.data.startswith("srv:"))
async def choose_service(callback: CallbackQuery, state: FSMContext) -> None:
    service = callback.data.split(":", maxsplit=1)[1]
    await state.update_data(service=service)
    await callback.message.edit_text(
        f"Service: <b>{service}</b>\nSelect an available time slot:",
        parse_mode="HTML",
        reply_markup=slots_inline_keyboard("slot"),
    )
    await state.set_state(BookingForm.slot)
    await callback.answer()


@router.callback_query(BookingForm.slot, F.data.startswith("slot:"))
async def choose_slot(callback: CallbackQuery, state: FSMContext) -> None:
    slot = callback.data.split(":", maxsplit=1)[1]
    if slot not in get_booked_slots():
        await state.update_data(slot=slot)
        await callback.message.edit_text(
            f"Slot: <b>{slot}</b>\nPlease enter your name (or send /cancel to stop):",
            parse_mode="HTML",
            reply_markup=menu_only_inline_keyboard(),
        )
        await state.set_state(BookingForm.name)
        await callback.answer()
        return

    await callback.message.edit_text(
        "That slot was just booked by someone else. Choose another slot:",
        reply_markup=slots_inline_keyboard("slot"),
    )
    await callback.answer("Slot is already taken", show_alert=True)


@router.message(BookingForm.name, ~F.text)
async def non_text_in_name(message: Message) -> None:
    await message.answer(
        "Please send plain text for your name (photos, stickers, voice, and files are not supported here), or send /cancel.",
        reply_markup=menu_only_inline_keyboard(),
    )


@router.message(BookingForm.name)
async def enter_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Please enter a valid name (at least 2 characters).", reply_markup=menu_only_inline_keyboard())
        return
    await state.update_data(name=name)
    await message.answer(
        "Great! Now enter your phone number or contact handle (or send /cancel):",
        reply_markup=menu_only_inline_keyboard(),
    )
    await state.set_state(BookingForm.phone)


@router.message(BookingForm.phone, ~F.text)
async def non_text_in_phone(message: Message) -> None:
    await message.answer(
        "Please send plain text for your phone number or contact handle, or send /cancel.",
        reply_markup=menu_only_inline_keyboard(),
    )


@router.message(BookingForm.phone)
async def enter_phone(message: Message, state: FSMContext, bot: Bot) -> None:
    phone = (message.text or "").strip()
    if len(phone) < 5:
        await message.answer("Please enter a valid phone number or contact.", reply_markup=menu_only_inline_keyboard())
        return

    data = await state.get_data()
    booking = create_booking(
        user_id=message.from_user.id,
        username=message.from_user.username,
        client_name=data["name"],
        phone=phone,
        service=data["service"],
        slot=data["slot"],
    )

    if not booking:
        await message.answer(
            "Sorry, this time slot is already booked. Please choose another available slot:",
            reply_markup=slots_inline_keyboard("slot"),
        )
        await state.set_state(BookingForm.slot)
        return

    booking["status"] = STATUS_PENDING
    await state.clear()

    await message.answer(
        "<b>Booking request submitted!</b>\n\n"
        f"• ID: <code>{booking['booking_id']}</code>\n"
        f"• Status: {booking['status']}\n"
        f"• Service: {booking['service']}\n"
        f"• Time: {booking['slot']}\n"
        f"• Name: {booking['client_name']}\n"
        f"• Contact: {booking['phone']}",
        parse_mode="HTML",
        reply_markup=bottom_menu_keyboard(message.from_user.id),
    )

    await bot.send_message(
        chat_id=ADMIN_ID,
        text=format_admin_booking_card("New booking received", booking),
        parse_mode="HTML",
        reply_markup=admin_booking_inline_keyboard(booking["booking_id"]),
    )


@router.callback_query(F.data == "menu:my_bookings")
async def cb_my_bookings(callback: CallbackQuery, state: FSMContext) -> None:
    await open_my_bookings(callback.message, state, callback.from_user.id, edit_existing=True)
    await callback.answer()


@router.callback_query(F.data.startswith("view:"))
async def cb_view_booking(callback: CallbackQuery) -> None:
    booking_id = callback.data.split(":", maxsplit=1)[1]
    bookings = get_user_bookings(callback.from_user.id)
    found = next((b for b in bookings if b["booking_id"] == booking_id), None)

    if not found:
        await callback.answer("Booking not found", show_alert=True)
        return

    is_closed = found["status"] in (STATUS_CANCELLED, STATUS_DECLINED)
    text = (
        f"<b>Booking <code>{found['booking_id']}</code></b>\n\n"
        f"• Status: {found['status']}\n"
        f"• Service: {found['service']}\n"
        f"• Time: {found['slot']}\n"
        f"• Name: {found['client_name']}\n"
        f"• Contact: {found['phone']}"
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=booking_actions_inline_keyboard(booking_id, is_closed),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("resched:"))
async def cb_reschedule_start(callback: CallbackQuery, state: FSMContext) -> None:
    booking_id = callback.data.split(":", maxsplit=1)[1]
    await state.update_data(reschedule_booking_id=booking_id)
    await state.set_state(BookingForm.reschedule_slot)
    await callback.message.edit_text(
        f"Select a new available time slot for <code>{booking_id}</code>:",
        parse_mode="HTML",
        reply_markup=slots_inline_keyboard("newslot", exclude_booking_id=booking_id),
    )
    await callback.answer()


@router.callback_query(BookingForm.reschedule_slot, F.data.startswith("newslot:"))
async def cb_reschedule_save(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    new_slot = callback.data.split(":", maxsplit=1)[1]
    data = await state.get_data()
    booking_id = data.get("reschedule_booking_id")
    await state.clear()

    updated = update_booking_slot(booking_id, callback.from_user.id, new_slot)
    if not updated:
        await callback.message.edit_text(
            "Could not update the booking (the slot may already be taken).",
            reply_markup=main_menu_inline_keyboard(),
        )
        await callback.answer()
        return

    updated["status"] = STATUS_RESCHEDULED
    await callback.message.edit_text(
        "<b>Time slot updated!</b>\n\n"
        f"• ID: <code>{updated['booking_id']}</code>\n"
        f"• Status: {updated['status']}\n"
        f"• Service: {updated['service']}\n"
        f"• New time: {updated['slot']}",
        parse_mode="HTML",
        reply_markup=main_menu_inline_keyboard(),
    )
    await callback.answer()

    await bot.send_message(
        chat_id=ADMIN_ID,
        text=format_admin_booking_card("Booking date changed (review required)", updated),
        parse_mode="HTML",
        reply_markup=admin_booking_inline_keyboard(updated["booking_id"]),
    )


@router.callback_query(F.data.startswith("cancel_ask:"))
async def cb_cancel_ask(callback: CallbackQuery) -> None:
    booking_id = callback.data.split(":", maxsplit=1)[1]
    await callback.message.edit_text(
        f"Are you sure you want to cancel booking <code>{booking_id}</code>?",
        parse_mode="HTML",
        reply_markup=confirm_cancel_inline_keyboard(booking_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel_yes:"))
async def cb_cancel_confirm(callback: CallbackQuery, bot: Bot) -> None:
    booking_id = callback.data.split(":", maxsplit=1)[1]
    cancelled = cancel_booking(booking_id, callback.from_user.id)

    if not cancelled:
        await callback.answer("Booking not found", show_alert=True)
        return

    cancelled["status"] = STATUS_CANCELLED
    await callback.message.edit_text(
        "<b>Booking cancelled</b>\n\n"
        f"• ID: <code>{cancelled['booking_id']}</code>\n"
        f"• Status: {cancelled['status']}\n"
        f"• Service: {cancelled['service']}\n"
        f"• Time: {cancelled['slot']}",
        parse_mode="HTML",
        reply_markup=main_menu_inline_keyboard(),
    )
    await callback.answer()

    await bot.send_message(
        chat_id=ADMIN_ID,
        text=format_admin_booking_card("Booking cancelled by client", cancelled),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm_flt:"))
async def cb_admin_filter(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Access denied", show_alert=True)
        return
    idx = int(callback.data.split(":", maxsplit=1)[1])
    await open_admin_bookings_list(callback.message, state, filter_idx=idx, edit_existing=True)
    await callback.answer()


@router.callback_query(F.data == "adm_list:ALL")
async def cb_admin_list_all(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Access denied", show_alert=True)
        return
    await open_admin_bookings_list(callback.message, state, filter_idx=0, edit_existing=True)
    await callback.answer()


@router.callback_query(F.data.startswith("adm_open:"))
async def cb_admin_open_booking(callback: CallbackQuery) -> None:
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Access denied", show_alert=True)
        return
    booking_id = callback.data.split(":", maxsplit=1)[1]
    booking = get_booking_by_id(booking_id)
    if not booking:
        await callback.answer("Booking not found", show_alert=True)
        return
    await callback.message.edit_text(
        format_admin_booking_card("Booking details", booking),
        parse_mode="HTML",
        reply_markup=admin_booking_inline_keyboard(booking_id, include_list_back=True),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_acc:"))
async def cb_admin_accept(callback: CallbackQuery, bot: Bot) -> None:
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Access denied", show_alert=True)
        return

    booking_id = callback.data.split(":", maxsplit=1)[1]
    updated = set_booking_status(booking_id, STATUS_CONFIRMED)
    if not updated:
        await callback.answer("Booking not found", show_alert=True)
        return

    updated["status"] = STATUS_CONFIRMED
    await callback.message.edit_text(
        format_admin_booking_card("Booking accepted", updated),
        parse_mode="HTML",
        reply_markup=admin_booking_inline_keyboard(booking_id),
    )
    await callback.answer("Accepted")

    await bot.send_message(
        chat_id=updated["user_id"],
        text=(
            "<b>Your booking date has been accepted!</b>\n\n"
            f"• ID: <code>{updated['booking_id']}</code>\n"
            f"• Status: {updated['status']}\n"
            f"• Service: {updated['service']}\n"
            f"• Time: {updated['slot']}"
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm_dec:"))
async def cb_admin_decline(callback: CallbackQuery, bot: Bot) -> None:
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Access denied", show_alert=True)
        return

    booking_id = callback.data.split(":", maxsplit=1)[1]
    updated = set_booking_status(booking_id, STATUS_DECLINED)
    if not updated:
        await callback.answer("Booking not found", show_alert=True)
        return

    updated["status"] = STATUS_DECLINED
    await callback.message.edit_text(
        format_admin_booking_card("Booking declined", updated),
        parse_mode="HTML",
        reply_markup=admin_booking_inline_keyboard(booking_id),
    )
    await callback.answer("Declined")

    await bot.send_message(
        chat_id=updated["user_id"],
        text=(
            "<b>Your booking request was declined.</b>\n\n"
            f"• ID: <code>{updated['booking_id']}</code>\n"
            f"• Status: {updated['status']}\n"
            f"• Service: {updated['service']}\n"
            f"• Time: {updated['slot']}"
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm_msg:"))
async def cb_admin_message_start(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Access denied", show_alert=True)
        return

    booking_id = callback.data.split(":", maxsplit=1)[1]
    booking = get_booking_by_id(booking_id)
    if not booking:
        await callback.answer("Booking not found", show_alert=True)
        return

    await state.update_data(reply_booking_id=booking_id)
    await state.set_state(BookingForm.admin_reply)
    await callback.message.answer(
        f"Type a message in English to send to <b>{booking['client_name']}</b> (<code>{booking_id}</code>):",
        parse_mode="HTML",
        reply_markup=admin_cancel_reply_inline_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "adm_cancel_msg")
async def cb_admin_message_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Message cancelled.")
    await callback.answer()


@router.message(BookingForm.admin_reply, ~F.text)
async def non_text_in_admin_reply(message: Message) -> None:
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(
        "Please send plain text for your message to the client, or click Cancel message.",
        reply_markup=admin_cancel_reply_inline_keyboard(),
    )


@router.message(BookingForm.admin_reply)
async def handle_admin_message_text(message: Message, state: FSMContext, bot: Bot) -> None:
    if message.from_user.id != ADMIN_ID:
        return

    text = (message.text or "").strip()
    if not text:
        await message.answer("Please enter a non-empty message.", reply_markup=admin_cancel_reply_inline_keyboard())
        return

    data = await state.get_data()
    booking_id = data.get("reply_booking_id")
    await state.clear()

    booking = get_booking_by_id(booking_id)
    if not booking:
        await message.answer("Booking not found.")
        return

    await bot.send_message(
        chat_id=booking["user_id"],
        text=(
            f"<b>Message regarding booking <code>{booking['booking_id']}</code>:</b>\n\n"
            f"{text}"
        ),
        parse_mode="HTML",
    )
    await message.answer(
        f"Message sent to <b>{booking['client_name']}</b> (<code>{booking_id}</code>).",
        parse_mode="HTML",
        reply_markup=bottom_menu_keyboard(ADMIN_ID),
    )


async def main() -> None:
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
