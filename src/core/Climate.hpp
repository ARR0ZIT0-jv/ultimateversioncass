#ifndef CLIMATE_HPP
#define CLIMATE_HPP

// Afinidad climatica de una enfermedad: multiplicador de la receptividad de cada nodo segun su latitud.
//   factor = 1   -> clima normal para la enfermedad (comportamiento original del motor)
//   factor = 0   -> la enfermedad NO puede transmitirse ni establecerse alli (p. ej. dengue en Rusia)
//   0 < f < 1    -> transmision reducida; f > 1 -> favorecida
// Es una funcion de |latitud| del centroide del nodo (los nodos del mundo son paises): aproximacion
// gruesa, no un modelo de temperatura por region. Perfil "global" = 1 en todas partes (sin efecto).
// Depende solo de la latitud, por eso es identico en todos los procesos y no rompe la reproducibilidad.

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <string>

enum class ClimateProfile : int { Global = 0, Tropical = 1, TropicalCalido = 2, Templado = 3, FrioTemplado = 4 };

inline bool parse_climate(const std::string& s, ClimateProfile& out) {
    if (s == "global")          { out = ClimateProfile::Global; return true; }
    if (s == "tropical")        { out = ClimateProfile::Tropical; return true; }
    if (s == "tropical_calido") { out = ClimateProfile::TropicalCalido; return true; }
    if (s == "templado")        { out = ClimateProfile::Templado; return true; }
    if (s == "frio_templado")   { out = ClimateProfile::FrioTemplado; return true; }
    return false;
}

inline const char* climate_name(ClimateProfile p) {
    switch (p) {
        case ClimateProfile::Tropical:       return "tropical";
        case ClimateProfile::TropicalCalido: return "tropical_calido";
        case ClimateProfile::Templado:       return "templado";
        case ClimateProfile::FrioTemplado:   return "frio_templado";
        default:                             return "global";
    }
}

// Interpolacion lineal por tramos sobre puntos (|lat|, factor); fuera del rango se mantiene el extremo.
inline double climate_interp(const double (*pts)[2], size_t n, double a) {
    if (a <= pts[0][0]) return pts[0][1];
    for (size_t k = 1; k < n; ++k)
        if (a <= pts[k][0]) {
            const double t = (a - pts[k - 1][0]) / (pts[k][0] - pts[k - 1][0]);
            return pts[k - 1][1] + t * (pts[k][1] - pts[k - 1][1]);
        }
    return pts[n - 1][1];
}

inline double climate_factor(ClimateProfile p, double lat) {
    const double a = std::fabs(lat);
    switch (p) {
        case ClimateProfile::Tropical: {          // dengue, ebola: vector/reservorio tropical; casos locales esporadicos hasta ~45 grados (Italia/Francia), 0 desde 50
            static const double T[][2] = {{0, 1.0}, {25, 1.0}, {35, 0.35}, {45, 0.05}, {50, 0.0}};
            return climate_interp(T, 5, a);
        }
        case ClimateProfile::TropicalCalido: {    // colera: agua calida; casi nula hacia el circulo polar
            static const double T[][2] = {{0, 1.0}, {35, 1.0}, {50, 0.4}, {65, 0.0}};
            return climate_interp(T, 4, a);
        }
        case ClimateProfile::Templado: {          // peste (pulgas/roedores): se inhibe solo en frio extremo
            static const double T[][2] = {{0, 1.0}, {55, 1.0}, {65, 0.3}, {70, 0.0}};
            return climate_interp(T, 4, a);
        }
        case ClimateProfile::FrioTemplado: {      // influenza/gripe: favorecida por el frio, atenuada en el tropico
            static const double T[][2] = {{0, 0.6}, {15, 0.7}, {40, 1.0}, {55, 1.2}};
            return climate_interp(T, 4, a);
        }
        default: return 1.0;
    }
}

#endif // CLIMATE_HPP
