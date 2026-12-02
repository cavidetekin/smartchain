// Detayda seçilen görünümün belleği (K-214 madde 14 f, docs/12 Ana–detay düzeni): detayın içeriği değişince sekmenin tablosu yeniden kurulur;
// seçilen görünüm (hazır ya da kayıtlı) bu bellekten okunur, varsayılana dönmez. Bellek `MasterDetail`'dedir: ekran açık kaldıkça sürer.
// Anahtar liste ve görünüm kapsamıdır (detay sekmesi başına). Kaydedilmemiş değişiklikler taşınmaz.
import { createContext } from "react";

export interface ViewChoice { id: number | null; preset: string | null }
export type ViewMemory = Map<string, ViewChoice>;

export const ViewMemoryContext = createContext<ViewMemory | null>(null);
