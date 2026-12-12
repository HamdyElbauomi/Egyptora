"""AI-003: the checks on model text don't trip on ordinary replies, and do catch links, emails and phone numbers."""

import pytest

from app.ai.llm import LLMError
from app.ai.safety import check_numbers, check_reply, links_and_contacts


@pytest.mark.parametrize(
    "text",
    [
        "Check-in on 2026-12-20, 3 nights.",
        "It costs 1,500 EGP, e.g. for two.",
        "Built around 1250 BC by Ramesses II.",
        "Day 2: 09:00-12:30 at Karnak.",
        "Hotel 2.0 near Luxor.Temple",
        "خليت اليوم التاني أخف: شلت خان الخليلي.",
    ],
)
def test_ordinary_replies_pass(text):
    assert links_and_contacts(text) == [] and check_reply(text) == text


@pytest.mark.parametrize(
    "text",
    ["Call +20 100 555 1234", "اتصل ٠١٠٠٥٥٥١٢٣٤", "visit www.x.example", "mail a@b.co", "go to https://x.io/pay"],
)
def test_links_and_contacts_are_refused(text):
    assert links_and_contacts(text)
    with pytest.raises(LLMError):
        check_reply(text)


def test_a_link_from_the_data_is_allowed_and_length_is_capped():
    assert check_reply("Tickets: www.egypt-tickets.gov.eg", sources="sold at www.egypt-tickets.gov.eg")
    with pytest.raises(LLMError):
        check_reply("x" * 601)


def test_numbers_must_come_from_the_notes():
    notes = "Built in 1250 BC. The hall has 134 columns. Ticket 200 EGP."
    check_numbers("It has 134 columns, from 1250 BC.", notes)
    check_numbers("فيها ١٣٤ عمود.", notes)  # Arabic digits are the same numbers
    with pytest.raises(LLMError):
        check_numbers("The ticket is 50 EGP.", notes)
