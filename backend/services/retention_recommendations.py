"""Business rules only. These suggestions never initiate contact."""

from backend.churn_config import BANDS


def suggest(row):
    p = row["churn_probability"]
    group = row.get("segment_id")
    if p is None:
        return (
            ["Test a comeback offer.", "Ask about barriers to returning."]
            if row.get("frequency")
            else ["Offer a guided introduction to the catalogue."]
        )
    if p >= BANDS[1] and group == "high-value":
        actions = [
            "Offer a personal win-back benefit.",
            "Review premium loyalty perks and ask for feedback.",
        ]
    elif p >= BANDS[1] and group == "new":
        actions = [
            "Test a second-order welcome offer.",
            "Offer onboarding and product guidance.",
        ]
    elif p < BANDS[0]:
        actions = [
            "Maintain the current contact schedule.",
            "Invite referrals or suggest complementary items.",
        ]
    elif group == "loyal":
        actions = [
            "Recognise repeat buying with points.",
            "Time a replenishment reminder to the usual order gap.",
        ]
    else:
        actions = [
            "Ask for feedback before offering an incentive.",
            "Test a targeted return offer.",
        ]
    if row.get("declining"):
        actions.append(
            "Check whether the customer needs a different replenishment schedule."
        )
    if row.get("spending_decline"):
        actions.append("Show lower-priced alternatives within the preferred category.")
    return actions
