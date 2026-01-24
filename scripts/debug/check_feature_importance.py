
import asyncio
from backend.database import AsyncSessionLocal, FeatureImportance, ModelVersion
from sqlalchemy import select

async def check_features():
    async with AsyncSessionLocal() as s:
        # Get latest model
        res_model = await s.execute(select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(1))
        model = res_model.scalars().first()
        
        if not model:
            print("No model found!")
            return

        print(f"Model ID: {model.id} ({model.model_type})")
        
        # Get features
        res = await s.execute(
            select(FeatureImportance)
            .where(FeatureImportance.model_version_id == model.id)
            .order_by(FeatureImportance.importance_score.desc())
        )
        features = res.scalars().all()
        
        print(f"Total features stored: {len(features)}")
        print("Top 20 Features:")
        for f in features:
            print(f" - {f.feature_name}: {f.importance_score:.4f}")

if __name__ == "__main__":
    asyncio.run(check_features())
