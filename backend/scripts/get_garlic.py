import asyncio, math
from app.db.database import init_db
from app.db.models import IngredientEvidence

async def run():
    await init_db()
    e = await IngredientEvidence.find_one(IngredientEvidence.ingredient_name == 'garlic')
    if e:
        ci_l = (e.credible_interval_lower or math.nan)*100
        ci_h = (e.credible_interval_upper or math.nan)*100
        mean = ((e.reaction_count+1)/(e.exposure_count+2))*100
        print(f'Garlic: Score={mean:.1f}%, Interval={ci_l:.1f}%-{ci_h:.1f}%, Exp={e.exposure_count}, Rxn={e.reaction_count}')
    else:
        print("Garlic not found")

if __name__ == "__main__":
    asyncio.run(run())
