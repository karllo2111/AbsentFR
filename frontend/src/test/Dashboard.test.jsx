import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { describe, it, expect, vi } from 'vitest';
import Dashboard from '../pages/Dashboard';
import api from '../services/api';

vi.mock('../services/api');

describe('Dashboard Component', () => {
  it('renders loading state initially', () => {
    api.get.mockReturnValue(new Promise(() => {})); // Never resolves
    render(
      <BrowserRouter>
        <Dashboard />
      </BrowserRouter>
    );
    expect(screen.getByText(/Loading attendance metrics/i)).toBeInTheDocument();
  });

  it('renders KPI stats and cards upon successful API response', async () => {
    api.get.mockResolvedValueOnce({
      data: {
        stats: {
          total_users: 25,
          active_users: 24,
          registered_faces: 20,
          present_today: 18,
          absent_today: 6,
          attendance_rate: 75.0,
          current_date: '2026-10-21',
          timezone: 'Asia/Jakarta',
        },
        trend: [
          { date: 'Mon, Oct 19', present_count: 15, total_users: 24 },
          { date: 'Tue, Oct 20', present_count: 18, total_users: 24 },
        ],
        recent_attendance: [
          {
            id: 1,
            user_id: 10,
            identity_number: 'EMP-001',
            user_name: 'John Doe',
            department: 'IT',
            attendance_date: '2026-10-21',
            check_in_at: '2026-10-21T08:30:00',
            session_code: 'REGULAR',
            status: 'PRESENT',
            verification_method: 'FACE_RECOGNITION',
          },
        ],
      },
    });

    render(
      <BrowserRouter>
        <Dashboard />
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('System Overview')).toBeInTheDocument();
      expect(screen.getByText('25')).toBeInTheDocument(); // Total users
      expect(screen.getByText('18')).toBeInTheDocument(); // Present today
      expect(screen.getByText('6')).toBeInTheDocument();  // Absent today
      expect(screen.getByText('75%')).toBeInTheDocument(); // Attendance rate
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });
  });
});
