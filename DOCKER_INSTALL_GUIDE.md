# Run NidusLab with Docker Desktop

1. Install and open Docker Desktop. Wait for it to finish starting.
2. Download and extract the NidusLab project folder. **Docker startup requires a copy that includes the project's Compose file.** The current project folder contains no Compose file, so its Docker frontend port cannot be verified yet.
3. Open Terminal in the extracted NidusLab folder.
4. Copy `backend/.env.example` to `backend/.env` and fill in your settings.
5. Build and start NidusLab:

   ```sh
   docker compose up -d --build
   ```

6. Check that the containers are running:

   ```sh
   docker compose ps
   ```

7. Open `http://localhost:<port>` in your browser. Replace `<port>` with the frontend's published **host port** from the Compose file. The same port appears in the `PORTS` column of `docker compose ps`.
8. To stop NidusLab, run:

   ```sh
   docker compose down
   ```
