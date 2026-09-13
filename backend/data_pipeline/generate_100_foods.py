import pandas as pd
import uuid

new_foods = [
    # 1-10: Indo-Chinese & Street
    ("Veg Momos", "Snacks", 150, 4.0, 2.0, 30.0, 2.0, [("Refined Flour", 30, "g"), ("Cabbage", 20, "g"), ("Carrot", 10, "g")]),
    ("Chicken Momos", "Snacks", 200, 10.0, 5.0, 25.0, 1.0, [("Refined Flour", 30, "g"), ("Chicken Minced", 30, "g"), ("Onion", 10, "g")]),
    ("Veg Hakka Noodles", "Indo-Chinese", 250, 6.0, 8.0, 40.0, 3.0, [("Noodles", 100, "g"), ("Cabbage", 20, "g"), ("Capsicum", 10, "g"), ("Soy Sauce", 5, "ml")]),
    ("Chilli Chicken", "Indo-Chinese", 280, 15.0, 12.0, 10.0, 1.0, [("Chicken", 100, "g"), ("Capsicum", 20, "g"), ("Onion", 20, "g"), ("Soy Sauce", 5, "ml")]),
    ("Gobi Manchurian", "Indo-Chinese", 220, 5.0, 10.0, 25.0, 3.0, [("Cauliflower", 100, "g"), ("Refined Flour", 20, "g"), ("Soy Sauce", 5, "ml")]),
    ("Paneer Manchurian", "Indo-Chinese", 300, 10.0, 15.0, 20.0, 1.0, [("Paneer", 100, "g"), ("Refined Flour", 20, "g"), ("Soy Sauce", 5, "ml")]),
    ("Egg Roll", "Snacks", 250, 10.0, 12.0, 25.0, 2.0, [("Wheat Flour", 50, "g"), ("Egg", 50, "g"), ("Onion", 10, "g")]),
    ("Chicken Roll", "Snacks", 300, 15.0, 15.0, 25.0, 2.0, [("Wheat Flour", 50, "g"), ("Chicken", 50, "g"), ("Onion", 10, "g")]),
    ("Veg Spring Roll", "Snacks", 200, 4.0, 10.0, 20.0, 2.0, [("Refined Flour", 30, "g"), ("Cabbage", 20, "g"), ("Carrot", 10, "g"), ("Oil", 10, "ml")]),
    ("Bread Pakora", "Snacks", 300, 6.0, 15.0, 35.0, 3.0, [("Bread", 50, "g"), ("Gram Flour", 30, "g"), ("Potato", 20, "g"), ("Oil", 15, "ml")]),
    
    # 11-20: Chaat & North Indian Snacks
    ("Aloo Tikki Chaat", "Snacks", 280, 5.0, 12.0, 40.0, 4.0, [("Potato", 50, "g"), ("Curd", 30, "g"), ("Tamarind Chutney", 10, "g")]),
    ("Raj Kachori", "Snacks", 350, 8.0, 18.0, 45.0, 5.0, [("Refined Flour", 30, "g"), ("Curd", 50, "g"), ("Sprouts", 20, "g"), ("Tamarind Chutney", 10, "g")]),
    ("Dahi Bhalla", "Snacks", 220, 7.0, 8.0, 30.0, 3.0, [("Urad Dal", 30, "g"), ("Curd", 50, "g"), ("Tamarind Chutney", 10, "g")]),
    ("Kanji Vada", "Snacks", 150, 5.0, 5.0, 20.0, 2.0, [("Moong Dal", 30, "g"), ("Mustard Seeds", 5, "g"), ("Water", 100, "ml")]),
    ("Ram Ladoo", "Snacks", 200, 6.0, 10.0, 25.0, 4.0, [("Moong Dal", 40, "g"), ("Radish", 20, "g"), ("Green Chutney", 10, "g")]),
    ("Mirchi Bada", "Snacks", 250, 5.0, 15.0, 30.0, 3.0, [("Green Chilli", 20, "g"), ("Gram Flour", 30, "g"), ("Potato", 20, "g"), ("Oil", 15, "ml")]),
    ("Soya Chaap Tikka", "Snacks", 220, 15.0, 10.0, 15.0, 4.0, [("Soya Chaap", 100, "g"), ("Curd", 20, "g"), ("Spices", 5, "g")]),
    ("Malai Soya Chaap", "Snacks", 280, 14.0, 18.0, 12.0, 3.0, [("Soya Chaap", 100, "g"), ("Cream", 20, "g"), ("Cashew", 10, "g")]),
    ("Dal Kachori", "Snacks", 250, 6.0, 14.0, 30.0, 3.0, [("Refined Flour", 30, "g"), ("Moong Dal", 20, "g"), ("Oil", 12, "ml")]),
    ("Khasta Kachori", "Snacks", 260, 5.0, 15.0, 32.0, 2.0, [("Refined Flour", 40, "g"), ("Urad Dal", 10, "g"), ("Oil", 12, "ml")]),
    
    # 21-30: Sweets & Desserts
    ("Rasmalai", "Dessert", 220, 6.0, 10.0, 25.0, 0.5, [("Milk", 100, "ml"), ("Sugar", 20, "g"), ("Cardamom", 1, "g")]),
    ("Kaju Katli", "Dessert", 150, 4.0, 10.0, 15.0, 1.0, [("Cashew", 25, "g"), ("Sugar", 15, "g")]),
    ("Jalebi with Rabri", "Dessert", 350, 5.0, 15.0, 50.0, 1.0, [("Refined Flour", 30, "g"), ("Sugar", 30, "g"), ("Milk", 50, "ml")]),
    ("Soan Papdi", "Dessert", 200, 3.0, 12.0, 25.0, 1.0, [("Gram Flour", 20, "g"), ("Sugar", 20, "g"), ("Ghee", 10, "g")]),
    ("Motichoor Ladoo", "Dessert", 180, 2.0, 8.0, 25.0, 1.0, [("Gram Flour", 20, "g"), ("Sugar", 20, "g"), ("Ghee", 8, "g")]),
    ("Besan Ladoo", "Dessert", 190, 4.0, 10.0, 22.0, 2.0, [("Gram Flour", 25, "g"), ("Sugar", 15, "g"), ("Ghee", 10, "g")]),
    ("Kheer Kadam", "Dessert", 160, 3.0, 5.0, 25.0, 0.5, [("Paneer", 15, "g"), ("Khoya", 15, "g"), ("Sugar", 15, "g")]),
    ("Cham Cham", "Dessert", 170, 4.0, 6.0, 26.0, 0.5, [("Paneer", 20, "g"), ("Sugar", 20, "g")]),
    ("Sandesh", "Dessert", 140, 5.0, 5.0, 18.0, 0.5, [("Paneer", 25, "g"), ("Sugar", 15, "g")]),
    ("Ghevar", "Dessert", 300, 4.0, 18.0, 35.0, 1.0, [("Refined Flour", 30, "g"), ("Ghee", 15, "g"), ("Sugar", 25, "g")]),
    
    # 31-40: North Indian Curries & Breads
    ("Paneer Bhurji", "North Indian", 250, 12.0, 18.0, 10.0, 2.0, [("Paneer", 80, "g"), ("Onion", 20, "g"), ("Tomato", 20, "g")]),
    ("Kadhai Mushroom", "North Indian", 200, 6.0, 12.0, 15.0, 4.0, [("Mushroom", 100, "g"), ("Capsicum", 30, "g"), ("Onion", 20, "g")]),
    ("Mushroom Matar", "North Indian", 180, 7.0, 10.0, 18.0, 5.0, [("Mushroom", 80, "g"), ("Green Peas", 40, "g"), ("Tomato", 30, "g")]),
    ("Aloo Methi", "North Indian", 160, 4.0, 8.0, 20.0, 6.0, [("Potato", 80, "g"), ("Fenugreek Leaves", 40, "g"), ("Oil", 5, "ml")]),
    ("Aloo Gajar Matar", "North Indian", 150, 4.0, 6.0, 22.0, 5.0, [("Potato", 50, "g"), ("Carrot", 40, "g"), ("Green Peas", 30, "g")]),
    ("Baingan Bhaja", "North Indian", 180, 3.0, 12.0, 15.0, 4.0, [("Eggplant", 100, "g"), ("Mustard Oil", 10, "ml"), ("Spices", 5, "g")]),
    ("Stuffed Bhindi", "North Indian", 170, 4.0, 10.0, 18.0, 5.0, [("Okra", 100, "g"), ("Gram Flour", 10, "g"), ("Oil", 8, "ml")]),
    ("Missi Roti", "North Indian", 150, 6.0, 4.0, 25.0, 4.0, [("Wheat Flour", 20, "g"), ("Gram Flour", 20, "g"), ("Onion", 10, "g")]),
    ("Tandoori Roti", "North Indian", 120, 4.0, 1.0, 25.0, 3.0, [("Wheat Flour", 40, "g")]),
    ("Garlic Naan", "North Indian", 180, 5.0, 6.0, 28.0, 2.0, [("Refined Flour", 40, "g"), ("Garlic", 5, "g"), ("Butter", 5, "g")]),
    
    # 41-50: South Indian Specials
    ("Pesarattu Dosa", "South Indian", 190, 8.0, 4.0, 28.0, 5.0, [("Green Gram", 40, "g"), ("Rice", 10, "g"), ("Green Chilli", 5, "g")]),
    ("Adai Dosa", "South Indian", 210, 9.0, 5.0, 30.0, 6.0, [("Rice", 20, "g"), ("Chana Dal", 10, "g"), ("Toor Dal", 10, "g")]),
    ("Ragi Roti", "South Indian", 160, 5.0, 3.0, 30.0, 6.0, [("Ragi Flour", 40, "g"), ("Onion", 15, "g")]),
    ("Neer Dose", "South Indian", 110, 2.0, 2.0, 22.0, 1.0, [("Rice", 30, "g"), ("Coconut", 10, "g")]),
    ("Appam with Stew", "South Indian", 250, 4.0, 12.0, 35.0, 3.0, [("Rice", 40, "g"), ("Coconut Milk", 50, "ml"), ("Potato", 20, "g")]),
    ("Idiyappam", "South Indian", 150, 3.0, 1.0, 32.0, 2.0, [("Rice Flour", 40, "g")]),
    ("Kuzhi Paniyaram", "South Indian", 180, 5.0, 6.0, 28.0, 3.0, [("Rice", 20, "g"), ("Urad Dal", 10, "g"), ("Oil", 5, "ml")]),
    ("Ven Pongal", "South Indian", 220, 6.0, 8.0, 30.0, 3.0, [("Rice", 30, "g"), ("Moong Dal", 20, "g"), ("Ghee", 5, "g")]),
    ("Sweet Pongal", "South Indian", 280, 4.0, 8.0, 48.0, 2.0, [("Rice", 30, "g"), ("Moong Dal", 10, "g"), ("Jaggery", 25, "g"), ("Ghee", 5, "g")]),
    ("Curd Semiya", "South Indian", 170, 5.0, 4.0, 28.0, 2.0, [("Vermicelli", 30, "g"), ("Curd", 50, "g")]),
    
    # 51-60: Maharashtrian & Gujarati
    ("Kanda Poha", "West Indian", 200, 4.0, 6.0, 35.0, 3.0, [("Flattened Rice", 50, "g"), ("Onion", 20, "g"), ("Peanuts", 10, "g")]),
    ("Sabudana Vada", "West Indian", 280, 3.0, 15.0, 35.0, 2.0, [("Tapioca Pearls", 40, "g"), ("Potato", 30, "g"), ("Peanuts", 10, "g")]),
    ("Puran Poli", "West Indian", 260, 6.0, 8.0, 42.0, 5.0, [("Wheat Flour", 30, "g"), ("Chana Dal", 20, "g"), ("Jaggery", 20, "g")]),
    ("Bharli Vangi", "West Indian", 200, 5.0, 14.0, 18.0, 6.0, [("Eggplant", 80, "g"), ("Peanuts", 20, "g"), ("Coconut", 10, "g")]),
    ("Zunka Bhakar", "West Indian", 240, 10.0, 8.0, 35.0, 7.0, [("Gram Flour", 40, "g"), ("Sorghum Flour", 40, "g"), ("Onion", 20, "g")]),
    ("Dhokla Khaman", "Gujarati", 160, 6.0, 4.0, 25.0, 3.0, [("Gram Flour", 40, "g"), ("Curd", 10, "g"), ("Oil", 3, "ml")]),
    ("Methi Thepla", "Gujarati", 180, 5.0, 8.0, 22.0, 4.0, [("Wheat Flour", 30, "g"), ("Fenugreek Leaves", 20, "g"), ("Curd", 10, "g")]),
    ("Khandvi", "Gujarati", 150, 5.0, 6.0, 20.0, 3.0, [("Gram Flour", 30, "g"), ("Curd", 30, "g")]),
    ("Undhiyu", "Gujarati", 220, 6.0, 12.0, 25.0, 7.0, [("Mixed Vegetables", 100, "g"), ("Muthiya", 20, "g"), ("Oil", 8, "ml")]),
    ("Patra", "Gujarati", 180, 5.0, 8.0, 22.0, 5.0, [("Colocasia Leaves", 50, "g"), ("Gram Flour", 20, "g"), ("Tamarind", 5, "g")]),
    
    # 61-70: Bengali & Eastern
    ("Luchi", "Bengali", 200, 3.0, 10.0, 25.0, 1.0, [("Refined Flour", 40, "g"), ("Oil", 8, "ml")]),
    ("Cholar Dal", "Bengali", 180, 8.0, 6.0, 25.0, 6.0, [("Chana Dal", 40, "g"), ("Coconut", 10, "g"), ("Ghee", 5, "g")]),
    ("Aloo Posto", "Bengali", 210, 4.0, 12.0, 25.0, 4.0, [("Potato", 80, "g"), ("Poppy Seeds", 15, "g"), ("Mustard Oil", 8, "ml")]),
    ("Fish Curry Bengali", "Bengali", 260, 18.0, 14.0, 8.0, 1.0, [("Fish", 100, "g"), ("Mustard Oil", 10, "ml"), ("Tomato", 20, "g")]),
    ("Kosha Mangsho", "Bengali", 320, 20.0, 22.0, 10.0, 2.0, [("Mutton", 100, "g"), ("Mustard Oil", 15, "ml"), ("Onion", 30, "g")]),
    ("Macher Jhol", "Bengali", 220, 15.0, 10.0, 8.0, 1.0, [("Fish", 80, "g"), ("Potato", 30, "g"), ("Mustard Oil", 8, "ml")]),
    ("Shukto", "Bengali", 150, 4.0, 6.0, 20.0, 5.0, [("Mixed Vegetables", 100, "g"), ("Bitter Gourd", 20, "g"), ("Milk", 20, "ml")]),
    ("Mishti Doi", "Bengali", 200, 6.0, 8.0, 26.0, 0.5, [("Milk", 100, "ml"), ("Jaggery", 20, "g")]),
    ("Roshogolla", "Bengali", 150, 4.0, 2.0, 30.0, 0.1, [("Paneer", 25, "g"), ("Sugar", 25, "g")]),
    ("Jhal Muri", "Bengali", 120, 3.0, 4.0, 20.0, 2.0, [("Puffed Rice", 20, "g"), ("Peanuts", 10, "g"), ("Mustard Oil", 2, "ml")]),
    
    # 71-80: Healthy / Salads / Soups
    ("Sprouts Salad", "Healthy", 100, 8.0, 2.0, 15.0, 6.0, [("Moong Sprouts", 50, "g"), ("Cucumber", 30, "g"), ("Tomato", 20, "g")]),
    ("Kachumber Salad", "Healthy", 40, 1.0, 0.5, 8.0, 3.0, [("Cucumber", 50, "g"), ("Tomato", 30, "g"), ("Onion", 20, "g")]),
    ("Tomato Soup", "Healthy", 80, 2.0, 2.0, 14.0, 3.0, [("Tomato", 100, "g"), ("Garlic", 5, "g"), ("Butter", 2, "g")]),
    ("Sweet Corn Soup", "Healthy", 110, 3.0, 2.0, 20.0, 2.0, [("Sweet Corn", 50, "g"), ("Corn Flour", 5, "g")]),
    ("Dal Soup", "Healthy", 130, 8.0, 2.0, 20.0, 6.0, [("Moong Dal", 30, "g"), ("Tomato", 20, "g"), ("Garlic", 5, "g")]),
    ("Oats Porridge", "Healthy", 150, 5.0, 3.0, 25.0, 4.0, [("Oats", 30, "g"), ("Milk", 100, "ml")]),
    ("Masala Oats", "Healthy", 160, 5.0, 4.0, 26.0, 5.0, [("Oats", 30, "g"), ("Mixed Vegetables", 30, "g")]),
    ("Fruit Salad", "Healthy", 90, 1.0, 0.5, 22.0, 4.0, [("Apple", 30, "g"), ("Banana", 30, "g"), ("Papaya", 40, "g")]),
    ("Vegetable Dalia", "Healthy", 180, 6.0, 4.0, 32.0, 7.0, [("Broken Wheat", 40, "g"), ("Mixed Vegetables", 40, "g")]),
    ("Quinoa Pulao", "Healthy", 200, 8.0, 6.0, 30.0, 6.0, [("Quinoa", 40, "g"), ("Mixed Vegetables", 40, "g")]),
    
    # 81-90: Non-Veg Curries & Starters
    ("Mutton Rogan Josh", "North Indian", 350, 22.0, 25.0, 8.0, 1.0, [("Mutton", 100, "g"), ("Ghee", 15, "g"), ("Yogurt", 20, "g")]),
    ("Chicken Chettinad", "South Indian", 320, 20.0, 22.0, 10.0, 3.0, [("Chicken", 100, "g"), ("Coconut", 20, "g"), ("Oil", 10, "ml")]),
    ("Fish Fry", "Indian", 250, 18.0, 15.0, 5.0, 1.0, [("Fish", 100, "g"), ("Semolina", 10, "g"), ("Oil", 10, "ml")]),
    ("Prawn Curry", "Coastal", 260, 20.0, 14.0, 10.0, 2.0, [("Prawns", 100, "g"), ("Coconut Milk", 30, "ml"), ("Tomato", 20, "g")]),
    ("Egg Roast Kerala Style", "South Indian", 220, 12.0, 14.0, 12.0, 3.0, [("Egg", 100, "g"), ("Onion", 40, "g"), ("Coconut Oil", 8, "ml")]),
    ("Chicken Korma", "North Indian", 340, 18.0, 24.0, 12.0, 2.0, [("Chicken", 100, "g"), ("Yogurt", 30, "g"), ("Cashew", 15, "g")]),
    ("Keema Matar", "North Indian", 310, 20.0, 20.0, 14.0, 4.0, [("Minced Meat", 100, "g"), ("Green Peas", 40, "g"), ("Onion", 20, "g")]),
    ("Tandoori Fish", "North Indian", 200, 22.0, 10.0, 4.0, 1.0, [("Fish", 100, "g"), ("Yogurt", 20, "g"), ("Mustard Oil", 5, "ml")]),
    ("Chicken Seekh Kebab", "North Indian", 220, 18.0, 14.0, 6.0, 2.0, [("Chicken Minced", 100, "g"), ("Onion", 15, "g"), ("Gram Flour", 5, "g")]),
    ("Mutton Seekh Kebab", "North Indian", 280, 20.0, 20.0, 5.0, 1.0, [("Mutton Minced", 100, "g"), ("Onion", 15, "g")]),
    
    # 91-100: Beverages & Extras
    ("Cold Coffee", "Beverage", 180, 6.0, 8.0, 22.0, 0.5, [("Milk", 150, "ml"), ("Sugar", 15, "g"), ("Coffee Powder", 5, "g")]),
    ("Sweet Lassi", "Beverage", 220, 7.0, 10.0, 28.0, 0.5, [("Curd", 150, "g"), ("Sugar", 20, "g")]),
    ("Salted Lassi", "Beverage", 120, 6.0, 8.0, 8.0, 0.5, [("Curd", 150, "g"), ("Salt", 2, "g")]),
    ("Jaljeera", "Beverage", 40, 1.0, 0.5, 8.0, 1.0, [("Mint", 10, "g"), ("Tamarind", 5, "g"), ("Water", 150, "ml")]),
    ("Aam Panna", "Beverage", 110, 1.0, 0.5, 26.0, 2.0, [("Raw Mango", 50, "g"), ("Jaggery", 20, "g"), ("Mint", 5, "g")]),
    ("Badam Milk", "Beverage", 240, 8.0, 12.0, 25.0, 2.0, [("Milk", 150, "ml"), ("Almond", 15, "g"), ("Sugar", 15, "g")]),
    ("Filter Kaapi", "Beverage", 90, 3.0, 4.0, 12.0, 0.2, [("Milk", 80, "ml"), ("Coffee Decoction", 20, "ml"), ("Sugar", 8, "g")]),
    ("Tender Coconut Water", "Beverage", 45, 0.5, 0.2, 10.0, 1.0, [("Coconut Water", 200, "ml")]),
    ("Sugarcane Juice", "Beverage", 180, 0.5, 0.1, 44.0, 0.2, [("Sugarcane", 200, "ml"), ("Ginger", 2, "g"), ("Lemon", 5, "ml")]),
    ("Rooh Afza Milk", "Beverage", 200, 6.0, 7.0, 28.0, 0.2, [("Milk", 150, "ml"), ("Rooh Afza", 20, "ml")])
]

def append_to_csvs():
    import os
    
    # Check current lengths
    foods_df = pd.read_csv('../data/raw/indb/indb_foods.csv')
    current_max_id = max(int(str(x).replace('FOOD', '')) for x in foods_df['id'])
    
    ing_df = pd.read_csv('../data/raw/indb/indb_ingredients.csv')
    existing_ingredients = {str(row['ingredient_name']).lower().strip(): str(row['id']) for _, row in ing_df.iterrows() if pd.notna(row['ingredient_name'])}
    current_max_ing_id = max(int(str(x).replace('ING', '')) for x in ing_df['id'])
    
    new_foods_data = []
    new_recipes_data = []
    new_ingredients_data = []
    
    for food in new_foods:
        name, category, cal, prot, fat, carb, fib, ingredients = food
        current_max_id += 1
        food_id = f"FOOD{current_max_id:03d}"
        
        new_foods_data.append({
            'id': food_id,
            'food_name': name,
            'food_group': category,
            'energy_kcal': cal,
            'protein_g': prot,
            'fat_g': fat,
            'carbohydrate_g': carb,
            'fibre_g': fib
        })
        
        for ing_name, qty, unit in ingredients:
            ing_lower = ing_name.lower().strip()
            if ing_lower not in existing_ingredients:
                current_max_ing_id += 1
                ing_id = f"ING{current_max_ing_id:03d}"
                existing_ingredients[ing_lower] = ing_id
                
                new_ingredients_data.append({
                    'id': ing_id,
                    'ingredient_name': ing_name,
                    'category': 'General',
                    'energy_kcal': 0, 'protein_g': 0, 'fat_g': 0, 'carbohydrate_g': 0, 'fibre_g': 0
                })
            else:
                ing_id = existing_ingredients[ing_lower]
                
            new_recipes_data.append({
                'food_id': food_id,
                'food_name': name,
                'ingredient_id': ing_id,
                'ingredient_name': ing_name,
                'quantity': qty,
                'unit': unit,
                'preparation_state': 'Raw'
            })
            
    # Append to files
    if new_foods_data:
        pd.DataFrame(new_foods_data).to_csv('../data/raw/indb/indb_foods.csv', mode='a', header=False, index=False)
    if new_ingredients_data:
        pd.DataFrame(new_ingredients_data).to_csv('../data/raw/indb/indb_ingredients.csv', mode='a', header=False, index=False)
    if new_recipes_data:
        pd.DataFrame(new_recipes_data).to_csv('../data/raw/indb/indb_recipes.csv', mode='a', header=False, index=False)
        
    print(f"Added {len(new_foods_data)} new foods.")
    print(f"Added {len(new_ingredients_data)} new ingredients.")
    print(f"Added {len(new_recipes_data)} new recipe mappings.")

if __name__ == '__main__':
    append_to_csvs()
