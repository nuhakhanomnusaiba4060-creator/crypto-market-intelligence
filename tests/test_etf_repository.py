
def test_get_history_with_date_filters(repository, session):
    now = datetime.now(timezone.utc)

    repository.save_flow(
        ticker="IBIT",
        net_flow=100,
        observed_at=now - timedelta(days=2),
    )

    repository.save_flow(
        ticker="IBIT",
        net_flow=200,
        observed_at=now - timedelta(days=1),
    )

    repository.save_flow(
        ticker="IBIT",
        net_flow=300,
        observed_at=now,
    )

    session.flush()

    records = repository.get_flow_history(
        "IBIT",
        start=now - timedelta(days=1),
        end=now,
    )

    assert len(records) == 2

    # SQLite may return naive datetimes.
    latest_time = records[0].observed_at

    if latest_time.tzinfo is None:
        latest_time = latest_time.replace(tzinfo=timezone.utc)

    assert latest_time == now
