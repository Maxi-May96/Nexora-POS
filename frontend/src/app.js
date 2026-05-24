const express = require('express');
const cookieParser = require('cookie-parser');
const axios = require('axios');
const path = require('path');
const dotenv = require('dotenv');

dotenv.config();

const app = express();
const PORT = process.env.PORT || 3000;
const API_URL = process.env.API_URL || 'http://backend:8000';

app.use(express.json());
app.use(express.urlencoded({ extended: true }));
app.use(cookieParser());

// Servir archivos estáticos
app.use(express.static(path.join(__dirname, 'public')));

// Configurar motor de plantillas EJS
app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'views'));

// Instancia configurada de Axios para peticiones al backend
const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  timeout: 5000,
});

// Middleware para verificar autenticación y cargar usuario
const checkAuth = async (req, res, next) => {
  const token = req.cookies.token;
  if (!token) {
    return res.redirect('/login');
  }
  try {
    // Validar token llamando a /auth/me en el backend
    const response = await api.get('/auth/me', {
      headers: { Authorization: `Bearer ${token}` }
    });
    req.user = response.data;
    res.locals.user = response.data; // Hacer el usuario accesible en todas las plantillas EJS
    res.locals.token = token;
    next();
  } catch (error) {
    // Si el token es inválido o expiró
    res.clearCookie('token');
    return res.redirect('/login');
  }
};

// Middleware para redirigir si ya está logueado
const redirectIfAuth = async (req, res, next) => {
  const token = req.cookies.token;
  if (token) {
    try {
      await api.get('/auth/me', {
        headers: { Authorization: `Bearer ${token}` }
      });
      return res.redirect('/dashboard');
    } catch (e) {
      res.clearCookie('token');
    }
  }
  next();
};

// --- RUTAS WEB ---

// Ruta Login
app.get('/login', redirectIfAuth, (req, res) => {
  res.render('login', { error: null });
});

// Procesar Login (envío de formulario)
app.post('/login', async (req, res) => {
  const { email, password } = req.body;
  try {
    const response = await api.post('/auth/login', { email, password });
    const { access_token } = response.data;
    
    // Guardar token en cookie segura (HTTPOnly en prod, pero en dev es simple)
    res.cookie('token', access_token, {
      httpOnly: true,
      maxAge: 60 * 60 * 1000 // 1 hora
    });
    
    res.redirect('/dashboard');
  } catch (error) {
    const errorMsg = error.response && error.response.data && error.response.data.detail
      ? error.response.data.detail
      : 'Credenciales inválidas o error de conexión.';
    res.render('login', { error: errorMsg });
  }
});

// Cerrar sesión
app.get('/logout', (req, res) => {
  res.clearCookie('token');
  res.redirect('/login');
});

// Dashboard Principal
app.get('/dashboard', checkAuth, async (req, res) => {
  try {
    const metricsResponse = await api.get('/dashboard/metrics', {
      headers: { Authorization: `Bearer ${req.cookies.token}` }
    });
    
    res.render('dashboard', {
      page: 'dashboard',
      metrics: metricsResponse.data,
      title: 'Dashboard | Nexora POS'
    });
  } catch (error) {
    console.error('Error cargando métricas:', error.message);
    res.render('dashboard', {
      page: 'dashboard',
      metrics: {
        ventas_hoy: 0,
        ventas_mes: 0,
        ganancia_neta: 0,
        ticket_promedio: 0,
        total_ventas_cantidad: 0,
        productos_bajo_stock: [],
        metodos_pago_populares: [],
        ultimas_ventas: []
      },
      title: 'Dashboard | Nexora POS',
      error: 'Error al obtener datos en tiempo real.'
    });
  }
});

// Módulo Inventario
app.get('/inventario', checkAuth, async (req, res) => {
  try {
    const [prodRes, catRes] = await Promise.all([
      api.get('/productos', { headers: { Authorization: `Bearer ${req.cookies.token}` } }),
      api.get('/categorias', { headers: { Authorization: `Bearer ${req.cookies.token}` } })
    ]);
    
    res.render('inventario', {
      page: 'inventario',
      productos: prodRes.data,
      categorias: catRes.data,
      title: 'Inventario | Nexora POS'
    });
  } catch (error) {
    console.error('Error cargando inventario:', error.message);
    res.render('inventario', {
      page: 'inventario',
      productos: [],
      categorias: [],
      title: 'Inventario | Nexora POS',
      error: 'Error al obtener inventario.'
    });
  }
});

// Módulo Caja
app.get('/caja', checkAuth, async (req, res) => {
  try {
    const [estadoRes, historialRes] = await Promise.all([
      api.get('/cajas/estado', { headers: { Authorization: `Bearer ${req.cookies.token}` } }),
      api.get('/cajas/historial', { headers: { Authorization: `Bearer ${req.cookies.token}` } })
    ]);
    
    let activeCajaDetails = null;
    if (estadoRes.data) {
      const detailRes = await api.get(`/cajas/${estadoRes.data.id}`, {
        headers: { Authorization: `Bearer ${req.cookies.token}` }
      });
      activeCajaDetails = detailRes.data;
    }
    
    res.render('caja', {
      page: 'caja',
      cajaActiva: activeCajaDetails,
      historial: historialRes.data,
      title: 'Control de Caja | Nexora POS'
    });
  } catch (error) {
    console.error('Error cargando datos de caja:', error.message);
    res.render('caja', {
      page: 'caja',
      cajaActiva: null,
      historial: [],
      title: 'Control de Caja | Nexora POS',
      error: 'Error al cargar módulo de caja.'
    });
  }
});

// Módulo Punto de Venta (POS)
app.get('/pos', checkAuth, async (req, res) => {
  try {
    const [prodRes, catRes, clientRes, cajaRes] = await Promise.all([
      api.get('/productos', { headers: { Authorization: `Bearer ${req.cookies.token}` } }),
      api.get('/categorias', { headers: { Authorization: `Bearer ${req.cookies.token}` } }),
      api.get('/clientes', { headers: { Authorization: `Bearer ${req.cookies.token}` } }),
      api.get('/cajas/estado', { headers: { Authorization: `Bearer ${req.cookies.token}` } })
    ]);
    
    res.render('pos', {
      page: 'pos',
      productos: prodRes.data,
      categorias: catRes.data,
      clientes: clientRes.data,
      cajaActiva: cajaRes.data,
      title: 'Punto de Venta | Nexora POS'
    });
  } catch (error) {
    console.error('Error cargando módulo POS:', error.message);
    res.redirect('/dashboard');
  }
});

// Redirigir la raíz al dashboard
app.get('/', (req, res) => {
  res.redirect('/dashboard');
});

// Iniciar servidor
app.listen(PORT, () => {
  console.log(`Frontend corriendo en el puerto ${PORT}`);
  console.log(`Conectándose al Backend en: ${API_URL}`);
});
