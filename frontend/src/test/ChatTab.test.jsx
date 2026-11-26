/**
 * Pruebas de componente del chat (Plan de Pruebas IEEE 829):
 * CP-02 / CP-03 validación de la entrada, CP-04 / CP-31 / CP-30 datos de sesión,
 * perfil y sede enviados a la API, CP-38 etiquetas accesibles.
 */
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useState } from 'react'
import axios from 'axios'
import ChatTab from '../components/ChatTab'

vi.mock('axios')

function Envoltura() {
  const [messages, setMessages] = useState([{ role: 'assistant', content: 'Hola', fuentes: [] }])
  const [perfil, setPerfil] = useState('pregrado')
  return <ChatTab messages={messages} setMessages={setMessages} perfil={perfil} setPerfil={setPerfil} />
}

const caja = () => screen.getByPlaceholderText(/Escribe tu pregunta/i)

beforeEach(() => {
  axios.post.mockReset()
  axios.post.mockResolvedValue({
    data: { respuesta: '## 📌 Respuesta\n\nOK\n\n## 📄 Fuentes\n\n• (Fuente: Reglamento)', fuentes: [],
            documentos_info: [], es_urgente: false, sesion_id: 'sesion-123', sede: 'medellin' },
  })
})

describe('ChatTab — validación de entrada', () => {
  it('CP-03: solo espacios no se envía y muestra un mensaje amigable', async () => {
    render(<Envoltura />)
    fireEvent.change(caja(), { target: { value: '     ' } })
    fireEvent.keyDown(caja(), { key: 'Enter' })
    expect(axios.post).not.toHaveBeenCalled()
    expect(await screen.findByText(/escribe (una|tu) pregunta/i)).toBeInTheDocument()
  })

  it('CP-02: un solo carácter se rechaza con mensaje', async () => {
    render(<Envoltura />)
    fireEvent.change(caja(), { target: { value: 'a' } })
    fireEvent.keyDown(caja(), { key: 'Enter' })
    expect(axios.post).not.toHaveBeenCalled()
    expect(await screen.findByText(/al menos 2 caracteres/i)).toBeInTheDocument()
  })

  it('CP-02: el campo limita la consulta a 1000 caracteres', () => {
    render(<Envoltura />)
    expect(caja()).toHaveAttribute('maxLength', '1000')
  })
})

describe('ChatTab — sesión, perfil y sede', () => {
  it('CP-04: reutiliza el sesion_id devuelto por la API en la pregunta de seguimiento', async () => {
    render(<Envoltura />)
    fireEvent.change(caja(), { target: { value: '¿Hasta cuándo puedo cancelar?' } })
    fireEvent.keyDown(caja(), { key: 'Enter' })
    await waitFor(() => expect(axios.post).toHaveBeenCalledTimes(1))
    await screen.findByText('OK')
    fireEvent.change(caja(), { target: { value: '¿Y si me paso de la fecha?' } })
    fireEvent.keyDown(caja(), { key: 'Enter' })
    await waitFor(() => expect(axios.post).toHaveBeenCalledTimes(2))
    expect(axios.post.mock.calls[1][1]).toMatchObject({ sesion_id: 'sesion-123' })
  })

  it('CP-19/CP-31: incluye el perfil Aspirante en el selector', () => {
    render(<Envoltura />)
    expect(screen.getByRole('combobox', { name: /perfil/i })).toContainHTML('aspirante')
  })

  it('CP-30: permite elegir la sede y la envía a la API', async () => {
    render(<Envoltura />)
    fireEvent.change(screen.getByRole('combobox', { name: /sede/i }), { target: { value: 'rionegro' } })
    fireEvent.change(caja(), { target: { value: '¿Dónde queda Bienestar?' } })
    fireEvent.keyDown(caja(), { key: 'Enter' })
    await waitFor(() => expect(axios.post).toHaveBeenCalled())
    expect(axios.post.mock.calls[0][1]).toMatchObject({ sede: 'rionegro' })
  })
})

describe('ChatTab — accesibilidad', () => {
  it('CP-38: el botón de enviar tiene nombre accesible', () => {
    render(<Envoltura />)
    expect(screen.getByRole('button', { name: /enviar/i })).toBeInTheDocument()
  })
})
