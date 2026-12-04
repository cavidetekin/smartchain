// Form grubu (docs/12 "Form grubu", 8.4A demo düzeltmesi): pencerede birbirine ait alanları başlık ve altındaki ince çizgiyle toplar
// (koşullu biçim kuralı: Koşul · Biçim · İkon · Önizleme; hesaplanan alan: Tanım · Formül · Gösterim · Toplam). Grup içinde alanlar alt alta;
// yan yana iki alan `FormPair` ile (iki eşit kolon). Sınıflar: `sc-form-group`, `sc-form-group-title`, `sc-form-pair`.
import { type ReactNode, useId } from "react";

export function FormGroup({ title, children, className }: { title: string; children: ReactNode; className?: string }) {
  const id = useId();
  return (
    <div className={`sc-form-group${className ? ` ${className}` : ""}`} role="group" aria-labelledby={id}>
      <div className="sc-form-group-title" id={id}>{title}</div>
      {children}
    </div>
  );
}

/** Grup içinde iki alan yan yana (eşit genişlik; tek alan verilirse sol yarıda durur). */
export function FormPair({ children }: { children: ReactNode }) {
  return <div className="sc-form-pair">{children}</div>;
}
