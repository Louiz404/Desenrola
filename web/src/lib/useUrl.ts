import { useEffect, useState } from "react";

/** Endereço temporário para mostrar um arquivo local sem enviá-lo. */
export function useUrl(arquivo: File): string | undefined {
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    const novo = URL.createObjectURL(arquivo);
    setUrl(novo);
    return () => URL.revokeObjectURL(novo);
  }, [arquivo]);
  return url;
}
