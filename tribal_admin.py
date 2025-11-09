# tribal_admin.py
from flask import Blueprint, render_template, jsonify

tribal_admin = Blueprint('tribal_admin', __name__)

@tribal_admin.route('/admin/tribal-dashboard')
def tribal_dashboard():
    """Dashboard for tribal gaming commission"""
    return render_template('tribal_dashboard.html')

@tribal_admin.route('/admin/revenue-reports')
def revenue_reports():
    """Generate tribal revenue reports"""
    revenue_data = {
        'daily_revenue': calculate_daily_revenue(),
        'monthly_revenue': calculate_monthly_revenue(),
        'game_breakdown': get_revenue_by_game(),
        'tribal_member_activity': get_tribal_member_stats()
    }
    return jsonify(revenue_data)

@tribal_admin.route('/admin/player-protection')
def player_protection():
    """Responsible gambling tools"""
    return render_template('player_protection.html')