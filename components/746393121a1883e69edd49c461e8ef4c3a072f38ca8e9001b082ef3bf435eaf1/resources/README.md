# Food data and calculation scope

`foods.json` contains nutrient records for five ingredients transcribed from the USDA FoodData Central SR Legacy CSV. It includes FDC IDs, values per 100 g, nutrient IDs and source row IDs from `food_nutrient.csv`. See `manifest.json` for digests of the complete download and the derived file.

FoodData Central publishes these data under CC0 1.0 Universal and requests attribution. This component uses the final April 2018 SR Legacy release. It checks the pinned digest of `foods.json` at runtime without network access.

For each ingredient, multiply the input mass in grams by the USDA value per 100 g and divide by 100. Sum the contributions across ingredients. The output uses milligrams for sodium, grams for other nutrient masses and kilocalories for energy. The recipe mass is the sum of all input masses. The calculation assumes no cooking loss and applies no nutrient retention factors.
