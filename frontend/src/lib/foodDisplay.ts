import { viNum } from "./labels";
import { foodMacroRoles, isProcessedDish } from "./mealPool";
import type { Food } from "./types";

export type FoodNutrients = {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
};

export function foodDisplayName(name: string | null | undefined): string {
  return (name || "")
    .replace(/\s*\(\s*sống\s*\)\s*$/i, "")
    .replace(/\s+sống\s*$/i, "")
    .trim();
}

export function foodRoleLabel(food: Food): string {
  const roles = foodMacroRoles(food);
  if (roles.has("complete")) return "Món ăn chế biến";
  if (roles.has("fruit")) return "Hoa quả";
  if (roles.has("protein") && (food.protein_g || 0) >= 15) return "Đạm";
  if (roles.has("carb") && (food.carbs_g || 0) >= 15 && !roles.has("produce")) return "Tinh bột";
  if (roles.has("produce")) return "Rau";
  if (roles.has("protein")) return "Đạm";
  if (roles.has("carb")) return "Tinh bột";
  if (roles.has("dairy")) return "Sữa";
  if (roles.has("fat")) return "Béo";
  return "";
}

export function foodKcalLine(food: Food): string {
  if (isProcessedDish(food)) {
    return `${viNum(food.calories)} calo / 1 suất`;
  }
  return `${viNum(food.calories)} calo / ${food.serving_size || "phần"}`;
}

export function servingIs100g(food: Food): boolean {
  return Math.abs((food.serving_grams || 0) - 100) < 0.51;
}

export function foodPer100g(food: Food): FoodNutrients | null {
  if (food.kcal_100g != null) {
    return {
      calories: food.kcal_100g,
      protein_g: food.protein_100g ?? 0,
      carbs_g: food.carbs_100g ?? 0,
      fat_g: food.fat_100g ?? 0,
    };
  }
  const grams = food.serving_grams;
  if (!grams || grams <= 0) return servingIs100g(food) ? foodServingNutrients(food) : null;
  const factor = 100 / grams;
  return {
    calories: food.calories * factor,
    protein_g: food.protein_g * factor,
    carbs_g: food.carbs_g * factor,
    fat_g: food.fat_g * factor,
  };
}

export function foodServingNutrients(food: Food): FoodNutrients {
  return {
    calories: food.calories,
    protein_g: food.protein_g,
    carbs_g: food.carbs_g,
    fat_g: food.fat_g,
  };
}

export const HIDDEN_FOOD_CATEGORY_SLUGS = new Set(["an-vat-do-uong", "mon-an-truyen-thong"]);

export function isHiddenFoodCategorySlug(slug: string | undefined | null): boolean {
  return Boolean(slug && HIDDEN_FOOD_CATEGORY_SLUGS.has(slug));
}
