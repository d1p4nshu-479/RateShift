# 💱 RateShift – Currency Converter

A Python-based currency conversion application featuring both a web application and a desktop application, allowing users to convert between international currencies using up-to-date exchange rates.

RateShift combines currency conversion, historical exchange rate analysis, interactive charts, conversion tracking and personalised rate monitoring within a user-friendly interface.

The application was developed using Python, with a shared currency conversion engine powering both interfaces. It integrates external exchange rate APIs to retrieve the latest available currency rates and historical exchange rate information.

## 📖 Project Overview

RateShift was developed to provide a convenient way of converting currencies while also allowing users to explore exchange rate movements over time.

Unlike a basic currency converter, the application offers additional functionality, including historical rate comparisons, saved currency pairs, conversion history, rate monitoring and downloadable conversion records.

The project is available in two versions:

Web Application: A browser-based currency converter developed using FastAPI, HTML, CSS and JavaScript.

Desktop Application: A standalone graphical application developed using Python and CustomTkinter.

Both versions share the same underlying currency conversion engine, ensuring consistent conversion calculations and exchange rate handling.

## ✨ Features

### 💱 Currency Conversion

- Convert between supported international currencies.
- Select source and destination currencies.
- Instantly calculate converted amounts.
- Swap currencies with a single action.
- Search for currencies using their codes.
- Display the exchange rate and its update date.
- Validate amounts and prevent invalid conversion requests.

### 🌍 Exchange Rate Information
- Retrieve the latest available exchange rates through external APIs.
- Support for multiple international currencies.
- Automatic exchange rate caching to reduce unnecessary API requests.
- Backup exchange rate service if the primary source is unavailable.
- Display previously retrieved rates when the service temporarily becomes unavailable.

### 📊 Historical Exchange Rate Analysis
- View historical exchange rate movements.
- Interactive exchange rate charts.
- Select different historical periods:
  - 1 Week
  - 1 Month
  - 3 Months
  - 1 Year
  - 5 Years
- Compare exchange rate movements between currencies.
- View historical rates in a tabular format.
- Explore exchange rates by individual dates.

### 📈 Currency Overview
- View quick exchange rate cards for popular currency pairs.
- Compare the selected amount across other currencies.
- View percentage changes over historical periods.
- Access frequently used currency pairs quickly.

### 📝 Conversion History
- Automatically record completed conversions when requested.
- View previous conversion amounts and exchange rates.
- Filter conversion history by:
  - All
  - Today
  - Last 7 Days
- Remove individual conversion records.
- Clear saved conversion history.
- Export conversion records as CSV.

### ⭐ Saved Currency Pairs
- Save frequently used currency pairs.
- Access saved pairs quickly.
- Remove saved pairs when no longer required.
- Personalise frequently used currency selections.

### 🔔 Rate Watch
- Set target exchange rates for selected currency pairs.
- Monitor whether an exchange rate reaches a specified value.
- Configure monitoring for rates above or below a target.
- View the current monitoring status.
- Remove existing rate watches.
- Rate watches are checked while the web application remains open. They do not send email or push notifications.

### 🖥 Desktop Application
- The desktop version provides a dedicated graphical interface with:
- Currency selection and conversion.
- Quick exchange rate cards.
- Light and dark appearance options.
- Exchange rate history charts.
- Conversion history management.
- Copy conversion results.
- Background API requests to keep the interface responsive.
- Local conversion history storage.

### 🛠 Technologies Used

- Technology 

- Python: Core application development and conversion logic

- FastAPI: Web application backend and API endpoints

- CustomTkinter: Desktop graphical user interface

- HTML5: Web application structure

- CSS3: Web application styling

- JavaScript: Frontend functionality and interactive charts

- Requests: External API communication

- Pillow: Desktop image handling

- Matplotlib: Not used; charts are rendered using JavaScript and SVG

## External APIs

### ExchangeRate-API / Open Exchange Rate API

Used to retrieve the latest available exchange rates:
- Primary service: Open Exchange Rates API endpoint (open.er-api.com)
- Backup service: ExchangeRate-API

### Frankfurter API

Used to retrieve historical exchange rate information for charts and comparisons.

Website: https://frankfurter.dev/

No API keys are required for the configured exchange rate services.

📂 Project Structure
 ---

 ```text
RateShift/
│
├── static/
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── logo.png
│   ├── favicon.png
│   ├── favicon.ico
│   └── apple-touch-icon.png
│
├── tests/
│   └── test_app.py
│
├── converter.py
├── web_app.py
├── desktop_app.py
├── setup_check.py
│
├── requirements.txt
├── requirements-desktop.txt
├── pytest.ini
├── render.yaml
│
├── start_website.bat
├── start_desktop.bat
├── build_exe.bat
│
└── README.md
```

---

### 🔐 Data Storage and Privacy

RateShift does not require API keys or private credentials for its configured exchange rate services.

The application stores user-specific information locally:

#### Web Application
- Conversion history is stored in the browser.
- Saved currency pairs are stored in the browser.
- Rate watches are stored in the browser.
- Browser storage uses localStorage.

#### Desktop Application
- Conversion history is saved locally in the user's home directory.
- The history file is named .rateshift_history.json.
- No money is transferred or financial transactions are performed. The application is intended for informational currency conversion and exchange rate monitoring.

---

### 📚 Programming Concepts Demonstrated

This project demonstrates practical experience in:

- Python Programming.
- Object-Oriented Programming.
- Modular Application Design.
- GUI Development.
- Web Application Development.
- REST API Development.
- External API Integration.
- HTTP Requests and Response Handling.
- Data Validation.
- Exception Handling.
- Multithreading.
- Caching Mechanisms.
- Data Processing.
- Interactive Data Visualisation.
- Unit Testing.
- Software Packaging and Deployment.

---

### 🎓 What I Learned

Developing RateShift strengthened my understanding of:

- Building desktop and web applications using Python.
- Designing a shared application engine for multiple interfaces.
- Integrating external APIs to retrieve exchange rate information.
- Developing backend endpoints using FastAPI.
- Creating graphical interfaces using CustomTkinter.
- Developing interactive frontend functionality using JavaScript.
- Processing and displaying historical financial data.
- Implementing caching and fallback mechanisms.
- Managing application state and locally stored information.
- Writing automated tests to validate application behaviour.
- Packaging desktop applications into executable files.
- Preparing Python applications for cloud deployment.

---

### 🚀 Future Improvements

Potential enhancements for future versions include:

- Additional currency comparison tools.
- More advanced historical data visualisations.
- Customisable dashboard layouts.
- Improved rate monitoring and notification functionality.
- Additional exchange rate data sources.
- Enhanced desktop application personalisation.
- More extensive automated testing.

---

### 📌 Important Notes

Exchange rates are reference rates and may not represent the exact rates offered by banks or financial institutions.

The latest rates are updated according to the external provider's update schedule and are not necessarily live market prices.

Historical data is retrieved from a separate provider and may differ slightly from the latest rate source.

Rate watches are only checked while the web application is open.

The application is intended for educational and informational purposes and does not execute financial transactions.

---

### 👨‍💻 Author

#### Dipanshu Vasant
