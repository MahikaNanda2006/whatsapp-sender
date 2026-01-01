WhatsApp Chess Tournament Notification System

A Python-based backend for sending WhatsApp notifications to chess tournament participants using the official WhatsApp Cloud API.

The system reads participant phone numbers from an Excel file and sends policy-compliant messages (approved templates or free-form replies within WhatsApp’s 24-hour window). It is designed for reliable backend messaging, not UI-heavy workflows.

What this does

Sends WhatsApp template messages for announcements, reminders, and updates

Supports free-form replies within WhatsApp’s engagement window

Uses the official Meta Cloud API (no scraping or unofficial automation)

Keeps messaging scalable and compliant with WhatsApp rules

Tech stack

Python

WhatsApp Cloud API (Meta)

pandas, requests, openpyxl

Excel for contact input

Status

Fully functional with a real WhatsApp Business number

Message delivery tested via both Postman and Python backend

Backend logic complete; documentation and cleanup in progress

This repository focuses on backend messaging logic. Configuration files, tokens, and user data are intentionally excluded.