# messaging-application

Client server message protocol for Python has been developed. The program operates on JSON over TCP protocol with new line messages, including secure authentication, text messaging, base64 file transfer, and contacts management in both directions. All data is kept in SQLite database. It was coded exclusively with Python built-in libraries.

# Features
Safe registration and login (hashed passwords with salt)

Instant text messaging with delivery online/offline

File transfer with specified size limits and sanitised paths

Contacts request and acceptance mechanism

Multi-threading server supporting multiple clients at once

Logging and error handling

# Structure

common/        Shared config loader & JSON protocol encoder/decoder

server/        Socket listener, SQLite wrapper, auth & file handlers

client/        CLI interface & background receiver thread

uploads/       Received files storage
