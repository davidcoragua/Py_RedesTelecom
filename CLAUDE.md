# Py_PortalCautivo

## Puerto

- Puerto de este sistema: **8088 (panel)**
- Pruebas o extra: **80 (portal WiFi UniFi) y 5500 (vista previa)**
- Usa solo estos puertos. No arranques este sistema en el puerto de otro, ni para una prueba.
- La tabla de todos los sistemas está en `D:\PROYECTOS CASTILLO\PUERTOS.md`. Si cambias un puerto, actualiza esa tabla.

## Estándar del Castillo (Excel único)

- Este sistema respeta el libro único `D:\PROYECTOS CASTILLO\Portal Estandar documentos\ESTANDAR CASTILLO SOFTWAR Y DATOS.xlsx` (hojas NORMA, BD, TABLAS y CATALOGOS). No hay otro libro: el antiguo `Estandar_de_Software_y_Gobierno_de_Datos_v1.2.xlsx` quedó archivado.
- El código de base, los nombres de tablas, la tecnología, la rama de GitHub y el enlace web son los de la fila de este sistema en la hoja BD.
- Cada tabla o vista nueva se registra en la hoja TABLAS de ese libro antes de pasar a QA. El libro no se guarda con openpyxl (borra sus listas desplegables y comentarios): se edita en Excel o en el XML de la hoja.
- El documento del estándar (Word, PDF y PPT) está en la misma carpeta: `Estandar_de_Software_y_Gobierno_de_Datos_v1.2.docx`.
