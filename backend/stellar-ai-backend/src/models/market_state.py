"""Database-backed state for the market data engine.

On Vercel the backend runs as serverless functions: instances don't share
memory, and any instance can be recycled between requests. Collected
snapshots and the trained model therefore live in the database, and each
request rebuilds the engine's state from it.
"""
from src.models.user import db

MAX_SNAPSHOTS = 1000
MODEL_STATE_ID = 1


class MarketSnapshot(db.Model):
    __tablename__ = 'market_snapshots'
    id = db.Column(db.Integer, primary_key=True)
    data = db.Column(db.JSON, nullable=False)


class ModelState(db.Model):
    """Single row (id=1) holding the result of the latest training run."""
    __tablename__ = 'model_state'
    id = db.Column(db.Integer, primary_key=True)
    is_trained = db.Column(db.Boolean, nullable=False, default=False)
    training_data = db.Column(db.JSON)


def load_engine_state(engine):
    """Populate a fresh engine with the stored snapshots and model state."""
    snapshots = db.session.execute(
        db.select(MarketSnapshot.data).order_by(MarketSnapshot.id)
    ).scalars().all()
    engine.historical_data = list(snapshots)

    # price_history is derived from the snapshots: collect_historical_data
    # records the same timestamp, price and volume in both.
    engine.price_history = {}
    for snapshot in engine.historical_data:
        for token in snapshot['tokens']:
            engine.price_history.setdefault(token['code'], []).append({
                'timestamp': snapshot['timestamp'],
                'price': token['price'],
                'volume': token['volume'],
            })

    state = db.session.get(ModelState, MODEL_STATE_ID)
    if state is not None:
        engine.is_trained = state.is_trained
        engine.training_data = state.training_data or []


def save_snapshot(snapshot):
    """Store a new snapshot and drop the oldest ones beyond MAX_SNAPSHOTS."""
    db.session.add(MarketSnapshot(data=snapshot))
    db.session.flush()
    oldest_kept = db.session.execute(
        db.select(MarketSnapshot.id)
        .order_by(MarketSnapshot.id.desc())
        .offset(MAX_SNAPSHOTS - 1)
        .limit(1)
    ).scalar()
    if oldest_kept is not None:
        db.session.execute(db.delete(MarketSnapshot).where(MarketSnapshot.id < oldest_kept))
    db.session.commit()


def save_model_state(is_trained, training_data):
    state = db.session.get(ModelState, MODEL_STATE_ID) or ModelState(id=MODEL_STATE_ID)
    state.is_trained = is_trained
    state.training_data = training_data
    db.session.add(state)
    db.session.commit()
