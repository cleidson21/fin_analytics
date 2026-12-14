import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(value: string | number) {
  return Number(value).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

export function colorForValue(value: number, invertido = false): string {
  if (value === 0) return "text-financial-neutral";
  if (invertido) return value > 0 ? "text-financial-negative" : "text-financial-positive";
  return value > 0 ? "text-financial-positive" : "text-financial-negative";
}

export function getScoreColor(score: number): string {
  if (score >= 66) return "text-financial-positive";
  if (score >= 41) return "text-warning-foreground";
  return "text-financial-negative";
}
