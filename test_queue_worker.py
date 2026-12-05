from queue_worker import MatterIntake, decide_matter_work


def test_matter_intake_produces_delivery_and_deadline_actions() -> None:
    item = MatterIntake("matter-42", "Aster Legal", "https://docs.example/signed/42", "2026-11-05")

    decision = decide_matter_work(item)

    assert decision.matter_id == "matter-42"
    assert decision.actions == (
        "matter_intake_recorded",
        "signed_document_delivery_requested",
        "deadline_follow_up_scheduled:2026-11-05",
    )
