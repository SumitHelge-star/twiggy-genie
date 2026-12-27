/**
 * Illustrative food photography URLs (Unsplash) mapped by dish image_key.
 * Note: Displayed purely as illustrative imagery for catalog dishes.
 */
const IMAGE_MAP: Record<string, string> = {
  biryani: "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=640&q=75",
  dosa: "https://images.unsplash.com/photo-1668236543090-82eba5ee5976?auto=format&fit=crop&w=640&q=75",
  idli: "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=640&q=75",
  vada_pav: "https://images.unsplash.com/photo-1606491956689-2ea866880c84?auto=format&fit=crop&w=640&q=75",
  medu_vada: "https://images.unsplash.com/photo-1630383249896-424e482df921?auto=format&fit=crop&w=640&q=75",
  upma: "https://images.unsplash.com/photo-1630409351241-e90e7f5e434d?auto=format&fit=crop&w=640&q=75",
  paratha: "https://images.unsplash.com/photo-1626074353765-517a681e40be?auto=format&fit=crop&w=640&q=75",
  butter_chicken: "https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?auto=format&fit=crop&w=640&q=75",
  chicken_curry: "https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=640&q=75",
  kathi_roll: "https://images.unsplash.com/photo-1626700051175-6818013e1d4f?auto=format&fit=crop&w=640&q=75",
  chinese_chicken: "https://images.unsplash.com/photo-1525755662778-989d0524087e?auto=format&fit=crop&w=640&q=75",
  paneer_curry: "https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=640&q=75",
  salad: "https://images.unsplash.com/photo-1540420773420-3366772f4999?auto=format&fit=crop&w=640&q=75",
  chaat: "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=640&q=75",
  pani_puri: "https://images.unsplash.com/photo-1601050690117-94f5f6fa8bd7?auto=format&fit=crop&w=640&q=75",
  pav_bhaji: "https://images.unsplash.com/photo-1606491956689-2ea866880c84?auto=format&fit=crop&w=640&q=75",
  prawn_curry: "https://images.unsplash.com/photo-1559847844-5315695dadae?auto=format&fit=crop&w=640&q=75",
  mutton_curry: "https://images.unsplash.com/photo-1545247181-516773cae754?auto=format&fit=crop&w=640&q=75",
  dal: "https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=640&q=75",
  chole: "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=640&q=75",
  khichdi: "https://images.unsplash.com/photo-1596797038530-2c107229654b?auto=format&fit=crop&w=640&q=75",
  rice: "https://images.unsplash.com/photo-1516714435131-44d6b64dc6a2?auto=format&fit=crop&w=640&q=75",
  fried_rice: "https://images.unsplash.com/photo-1603133872878-684f208fb84b?auto=format&fit=crop&w=640&q=75",
  noodles: "https://images.unsplash.com/photo-1585032226651-759b368d7246?auto=format&fit=crop&w=640&q=75",
  manchurian: "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=640&q=75",
  egg: "https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=640&q=75",
  gulab_jamun: "https://images.unsplash.com/photo-1666190092159-3171cf0fbb12?auto=format&fit=crop&w=640&q=75",
  rasmalai: "https://images.unsplash.com/photo-1666190092159-3171cf0fbb12?auto=format&fit=crop&w=640&q=75",
  dessert: "https://images.unsplash.com/photo-1666190092159-3171cf0fbb12?auto=format&fit=crop&w=640&q=75",
  thali: "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=640&q=75",
  indian_food: "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=640&q=75",
};

const CUISINE_MAP: Record<string, string> = {
  "South Indian": IMAGE_MAP.dosa,
  "North Indian": IMAGE_MAP.paneer_curry,
  Biryani: IMAGE_MAP.biryani,
  Chinese: IMAGE_MAP.noodles,
  "Street Food": IMAGE_MAP.chaat,
  Healthy: IMAGE_MAP.salad,
  Seafood: IMAGE_MAP.prawn_curry,
  Desserts: IMAGE_MAP.gulab_jamun,
};

export function getDishImage(imageKey?: string, dishName?: string): string {
  if (imageKey && IMAGE_MAP[imageKey]) return IMAGE_MAP[imageKey];
  const n = (dishName || "").toLowerCase();
  if (n.includes("biryani")) return IMAGE_MAP.biryani;
  if (n.includes("dosa")) return IMAGE_MAP.dosa;
  if (n.includes("idli")) return IMAGE_MAP.idli;
  if (n.includes("paneer")) return IMAGE_MAP.paneer_curry;
  if (n.includes("noodle")) return IMAGE_MAP.noodles;
  if (n.includes("fried rice")) return IMAGE_MAP.fried_rice;
  if (n.includes("prawn")) return IMAGE_MAP.prawn_curry;
  if (n.includes("chicken")) return IMAGE_MAP.butter_chicken;
  if (n.includes("salad")) return IMAGE_MAP.salad;
  if (n.includes("jamun")) return IMAGE_MAP.gulab_jamun;
  return IMAGE_MAP.indian_food;
}

export function getCuisineImage(cuisine?: string): string {
  return (cuisine && CUISINE_MAP[cuisine]) || IMAGE_MAP.indian_food;
}
