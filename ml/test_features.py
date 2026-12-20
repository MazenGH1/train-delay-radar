import duckdb

from ml.features import coverage, samples


def test_time_boundary():
    with duckdb.connect() as db:
        db.execute("""create table fact_observed_arrivals as
           select 'Paris' station_key, d::date service_date,
                  t::timestamptz scheduled_arrival, s delay_seconds from (values
           ('2026-12-15','2026-12-15 17:00:00+00',300),
           ('2026-12-15','2026-12-15 22:59:00+00',600),
           ('2026-12-16','2026-12-16 12:00:00+00',0),
           ('2026-12-16','2026-12-17 01:00:00+00',0),
           ('2026-12-17','2026-12-17 04:00:00+00',301)
           ) f(d,t,s)""")
        x, y, w = samples(db, True)
        assert x.tolist() == [["Paris", "18", "2"]]
        assert y.tolist() == [0] and w.sum() == 1
        assert samples(db, False)[1].tolist() == [1]
        assert coverage(db)["2026-12-10"] == 0
