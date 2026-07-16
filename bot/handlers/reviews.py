from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select, desc

from bot.db.engine import SessionLocal
from bot.db.models import Review, User
from bot.keyboards.inline import home_button
from bot.utils.messaging import render

router = Router(name="reviews")


class ReviewFlow(StatesGroup):
    entering_text = State()


@router.callback_query(F.data.startswith("review:rate:"))
async def review_rate(call: CallbackQuery, state: FSMContext):
    _, _, order_id_str, stars_str = call.data.split(":")
    await state.update_data(review_order_id=int(order_id_str), review_stars=int(stars_str))
    await state.set_state(ReviewFlow.entering_text)
    await render(call, "✍️ Thanks! Add a short comment about your order (or send '-' to skip):", home_button())


@router.message(ReviewFlow.entering_text)
async def review_text(message: Message, state: FSMContext, db_user: User):
    data = await state.get_data()
    text = "" if message.text and message.text.strip() == "-" else (message.text or "")
    async with SessionLocal() as session:
        session.add(Review(
            user_id=db_user.id, order_id=data["review_order_id"],
            rating=data["review_stars"], text=text.strip(),
        ))
        await session.commit()
    await state.clear()
    await message.answer("🌟 Thanks for your feedback! It'll appear once approved by our team.", reply_markup=home_button())


@router.callback_query(F.data == "nav:reviews")
async def show_reviews(call: CallbackQuery):
    async with SessionLocal() as session:
        result = await session.execute(
            select(Review).where(Review.is_approved == True).order_by(desc(Review.created_at)).limit(8)
        )
        reviews = result.scalars().all()

    if not reviews:
        await render(call, "⭐ No reviews yet — be the first to order and leave one!", home_button())
        return

    lines = ["⭐ <b>Customer Reviews</b>\n"]
    for r in reviews:
        stars = "⭐" * r.rating
        snippet = f" — {r.text}" if r.text else ""
        lines.append(f"{stars}{snippet}")
    await render(call, "\n".join(lines), home_button())
