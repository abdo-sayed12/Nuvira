type ClassValue =
  | string
  | number
  | boolean
  | null
  | undefined
  | ClassValue[];

export function cn(...inputs: ClassValue[]): string {
  const classes: string[] = [];

  const push = (item: ClassValue) => {
    if (!item) return;
    if (Array.isArray(item)) {
      item.forEach(push);
    } else if (typeof item === "string" || typeof item === "number") {
      const trimmed = String(item).trim();
      if (trimmed) classes.push(trimmed);
    }
  };

  inputs.forEach(push);
  return classes.join(" ");
}
