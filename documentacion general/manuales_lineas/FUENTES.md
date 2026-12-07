# Manuales oficiales de las líneas genéticas

Estos son los manuales de los que salen los estándares que usa AviSmart para comparar cada lote: peso, ganancia,
consumo y conversión. Las tablas están copiadas en `backend/app/estandares.py`.

Consultados el 06/12/2026. Todos son de descarga pública en el sitio de cada empresa.

| Línea | Documento | Edición | Página de la tabla (aves mixtas, métrico) | Enlace oficial |
|---|---|---|---|---|
| Ross 308 | Ross 308/308 FF Broiler Performance Objectives (Aviagen) | 2022 | 4 | [aviagen.com](https://aviagen.com/assets/Tech_Center/Ross_Broiler/RossxRoss308-BroilerPerformanceObjectives2022-EN.pdf) |
| Cobb 500 | Cobb500 Broiler Performance & Nutrition Supplement (Cobb-Vantress) | 2022 | 4 | [cobbgenetics.com](https://www.cobbgenetics.com/assets/Cobb-Files/2022-Cobb500-Broiler-Performance-Nutrition-Supplement.pdf) |
| Arbor Acres | Arbor Acres Plus Broiler Performance Objectives (Aviagen) | 2022 | 2 y 3 | [aviagen.com](https://aviagen.com/assets/Tech_Center/AA_Broiler/ArborAcres-BroilerPerformanceObjectives2022-EN.pdf) |
| Hubbard | Efficiency Plus Broiler Performance Objectives (Hubbard) | 2023 | 2 | [hubbardbreeders.com](https://www.hubbardbreeders.com/wp-content/uploads/2025/09/broiler-performance-objectives-efficiency-plus-enespt-20230925-1.pdf) |

## Copias guardadas en esta carpeta

| Archivo | SHA-256 |
|---|---|
| Ross308_Objetivos_2022_Aviagen.pdf | `79f58ef6417310669e9784a928705f9d9bd005dc6c5b1f6b1dd836b061eab5d5` |
| Cobb500_Suplemento_2022_CobbVantress.pdf | `415713500289f629cf61efdd0c6d7de626d233bb9af2fad79da26860b9c30a2c` |
| ArborAcresPlus_Objetivos_2022_Aviagen.pdf | `68c99263917c9eef8102a6a39381aae65377a1c5ae954bb017410f9fa869f4b9` |
| HubbardEfficiencyPlus_Objetivos_2023.pdf | `4198788a8e8d3b51317aa740896fe8c7b39d4ef7c4cd5d517c6fd2f30c676d6f` |

El SHA-256 sirve para comprobar que la copia es la misma que se usó. Si el enlace oficial cambia de versión, los valores
pueden variar: hay que volver a extraer las tablas y correr `tests/test_estandares.py`.

Los PDF no se suben al repositorio (ver `.gitignore`) porque son documentos de cada empresa. Para mostrarlos en la
web se enlaza al sitio oficial.

## Qué se tomó de cada manual

- **Columnas:** peso vivo, consumo diario, consumo acumulado y conversión (FCR), día a día del 0 al 56.
- **Tipo de ave:** aves mixtas ("as hatched"), que es como llegan los pollitos a las granjas.
- **Cómo cuentan los manuales:**
  - el consumo es por ave viva;
  - el FCR es el consumo acumulado dividido entre el peso vivo, incluye el peso de llegada y no descuenta la mortalidad.
- **Cobb** no publica el consumo de los días 0 a 6.
- **Hubbard** publica el FCR con dos decimales. En AviSmart se usa el consumo acumulado dividido entre el peso.
- **Mortalidad:** ningún manual publica un objetivo.
- **Condiciones:** son objetivos con buen manejo y a baja altura. En el altiplano lo habitual es quedar por debajo.

## Pendiente: mostrarlo en la web principal (todavía no aplicado)

Dos opciones:
1. En la sección de la página de inicio que menciona las cuatro líneas, agregar enlaces "Ver manual oficial" a cada PDF del sitio de la empresa.
2. Una sección o página con la comparación de ejemplo (lote vs. manual) y, debajo, las cuatro fuentes con sus enlaces.

La frase actual de la página de inicio está en `frontend/src/pages/Landing.tsx` ("Peso, ganancia, consumo y conversión comparados con los manuales…").
