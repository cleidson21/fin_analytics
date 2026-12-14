import { useState, useEffect } from "react";
import { APIRequestError, requestFromAPI } from "@/lib/api";

export interface AssetAllocation {
  asset_class: string;
  current_total: string;
  current_total_value: number;
}

export interface PositionDetail {
  ticker: string;
  asset_class: string;
  asset_subclass: string;
  quantidade: string;
  preco_medio: string;
  valor_investido: string;
  valor_atual: string;
  ganho: string;
  peso_percentual: string;
  quantidade_value?: number;
  preco_medio_value?: number;
  valor_investido_value?: number;
  valor_atual_value: number;
  ganho_value?: number | null;
  peso_percentual_value: number;
  has_market_value: boolean;
  market_data_provider?: string | null;
  market_price?: number;
  price_date: string | null;
  position_date: string;
}

interface AllocationResponse {
  by_class: { name: string; market_value: number }[];
  by_asset: {
    name: string; asset_class: string; quantity: number; avg_price: number; invested_value: number;
    market_value: number | null; profit: number | null; allocation_percent: number;
    has_market_value: boolean; market_data_provider: string | null; market_price: number | null;
    price_date: string | null; position_date: string;
  }[];
}

export function useAllocationData() {
  const [allocation, setAllocation] = useState<AssetAllocation[]>([]);
  const [positions, setPositions] = useState<PositionDetail[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isError, setIsError] = useState(false);
  const [isUncertified, setIsUncertified] = useState(false);
  const [marketAttempt, setMarketAttempt] = useState(0);
  const [marketLoading, setMarketLoading] = useState(false);
  const [marketUnavailable, setMarketUnavailable] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const includeMarket = marketAttempt > 0;
    async function loadData() {
      try {
        const wealth = await requestFromAPI<AllocationResponse>(`/investments/dashboard/allocation?include_market=${includeMarket}`, { signal: controller.signal });

        if (controller.signal.aborted) return;

        const allocMapped: AssetAllocation[] = wealth.by_class.map(cls => ({
          asset_class: cls.name,
          current_total: String(cls.market_value),
          current_total_value: cls.market_value,
        }));

        const posMapped: PositionDetail[] = wealth.by_asset.map(asset => ({
          ticker: asset.name,
          asset_class: asset.asset_class,
          asset_subclass: "N/A",
          quantidade: String(asset.quantity),
          preco_medio: String(asset.avg_price),
          valor_investido: String(asset.invested_value),
          valor_atual: asset.market_value === null ? "" : String(asset.market_value),
          ganho: asset.profit === null ? "" : String(asset.profit),
          peso_percentual: String(asset.allocation_percent),
          quantidade_value: asset.quantity,
          preco_medio_value: asset.avg_price,
          valor_investido_value: asset.invested_value,
          valor_atual_value: asset.market_value ?? asset.invested_value,
          ganho_value: asset.profit,
          peso_percentual_value: asset.allocation_percent,
          has_market_value: asset.has_market_value,
          market_data_provider: asset.market_data_provider,
          market_price: asset.market_price ?? undefined,
          price_date: asset.price_date,
          position_date: asset.position_date,
        }));

        setAllocation(allocMapped);
        setPositions(posMapped);
        if (includeMarket) setMarketUnavailable(posMapped.some(position => !position.has_market_value));
      } catch (error) {
        if (controller.signal.aborted || (error instanceof DOMException && error.name === "AbortError")) return;
        if (error instanceof APIRequestError && (error.status === 409 || error.code === "LEGACY_ALLOCATION_UNCERTIFIED")) {
          setIsUncertified(true);
          setAllocation([]);
          setPositions([]);
          setIsError(false);
        } else if (includeMarket) {
          setMarketUnavailable(true);
        } else {
          setIsError(true);
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
          setMarketLoading(false);
        }
      }
    }
    void loadData();
    return () => controller.abort();
  }, [marketAttempt]);

  const totalAssets = positions.length;
  
  // Sort positions by value desc
  const sortedPositions = [...positions].sort((a, b) => b.valor_atual_value - a.valor_atual_value);
  const top5 = sortedPositions.slice(0, 5);
  
  const totalValue = positions.reduce((acc, p) => acc + p.valor_atual_value, 0);
  const top5Value = top5.reduce((acc, p) => acc + p.valor_atual_value, 0);
  const top5Concentration = totalValue > 0 ? (top5Value / totalValue) * 100 : 0;

  let dominantClass = { name: "N/A", percentage: 0 };
  if (allocation.length > 0 && totalValue > 0) {
    const sortedAlloc = [...allocation].sort((a, b) => b.current_total_value - a.current_total_value);
    dominantClass = {
      name: sortedAlloc[0].asset_class,
      percentage: (sortedAlloc[0].current_total_value / totalValue) * 100
    };
  }

  // Very simple diversification score: penalizes high top-5 concentration and rewards number of assets
  const calcScore = () => {
    if (totalAssets === 0) return 0;
    let score = 100;
    // penalty for top 5 concentration > 30%
    if (top5Concentration > 30) {
      score -= (top5Concentration - 30) * 1.5; 
    }
    // penalty for few assets
    if (totalAssets < 10) score -= (10 - totalAssets) * 2;
    return Math.max(0, Math.min(100, Math.round(score)));
  };

  const diversificationScore = calcScore();

  return {
    allocation,
    positions: sortedPositions,
    top5,
    top5Concentration,
    totalAssets,
    dominantClass,
    diversificationScore,
    marketLoading,
    marketUnavailable,
    loadMarket: () => {
      setMarketLoading(true);
      setMarketUnavailable(false);
      setMarketAttempt(value => value + 1);
    },
    isLoading,
    isError,
    isUncertified
  };
}
