## INF1103 Project

### Problem Statement and Target Users  

Many individuals lack familiarity within the (second-hand) car market and have limited experience evaluating cars independently. Most buyers are unwilling to invest a significant amount of time assessing every listing.Manually reviewing each car's proposition can get tedious and error-prone at times. Our smart car listing decision system addresses this by identifying listings that align with the user’s requirement,reducing the sense of being overwhelmed. It provides a pre-assessment check on available listings according to their requirements, guiding them through this process while providing assurance in their decision making. The application narrows hundreds of listings down to 3-5 curated results, based on suitability, risks, and confidence score. Within the risk assessment, a prediction will be given for the potential issues that could happen, giving buyers foresights to problems that might go unnoticed.

### User Inputs

The user would only need to provide a few simple sentences of what type of car they need and desire. For example: “I have a family of 6. I don’t need a fancy car, but one that can last reliably long with low maintenance and is also not fuel-hungry” - Afterwards, we would scrape marketplaces such as carousell, facebook marketplace and SgCarMart using web scraping. The dataset and user input would then be sent into AI for evaluation. 

### Use of AI 

1. Evaluating confidence score
	- Multiple factors to be evaluated  (e.g: Missing data, Accident History etc) to produce an overall confidence score for a listing, providing users with an easier time analysing different car listings
2. Extraction and formatting of raw data
	- Listings are usually written in an inconsistent or incomplete format. AI will parse the data in a structured format such that it is able to be used by other functions in the app.
3. Interpreting vague or subjective seller signals into usable ones
	- Sellers who use vocabulary such as “lightly used” or “well maintained” without any physical proof can be read by the AI who translates it into a markable metric that can be used to provide more details about the car. For example, listings descriptions such as “lightly used” with no evidence would be graded with a low confidence score.
4. Checking for blind spots
	- Highlight any datasets that might potentially be missed out on by users
5. Cleaning of unwanted data
	- Data that are not usable and cannot be grouped will be discarded by AI, text that are in short forms or holds no absolute meaning for the output

An example of what the AI would output would be; price (how much does it cost), registration year(when did the car get first registered), mileage (how much mileage does the car have) etc.

### Business Rules 
1. User preference matching
	- Reject or lower the ranking of listings that exceed the user’s maximum budget
	- Flag listings with mileage above the user’s maximum
	- Flag listings below the user’s minimum manufacturing year
	- Check preferred fuel type and transmission against the user’s preferences
2. Risk scoring
	Based on the durability of the car
	- Accident history -> +30 risk
	- Missing servicing record -> +15 risk
	- Very high mileage -> +20 risk
	- Multiple previous owner -> +10 risk
	- Other significant issues identified by AI -> additional risk points based on predefined rules
	- The total risk score will be used to classify the listing as Low, Medium, or High Risk
3. Multi-Condition Decision Rule
	- The system will use a risk appetite system rather than just automatically rejecting a car listing because it falls short of the user's preferences. This allows for potential vehicles to be recommended for the user while also clearly highlighting the mismatch. For example, if the user’s maximum budget is $100,000, vehicles slightly above the budget may still be considered if they fall within the defined tolerance range. The system will flag these vehicles as “Above budget”.
4. Confidence score (vague or inaccurate listing)
	- Important missing information such as accident history, servicing records, or COE information will lower the confidence score. For example if both car A and B has a risk score of 70/100 but car A has a confidence score of 90% however car B has a confidence score of 45%, the system will flag car A as “High risk, high confidence” but car B will be flagged as “High risk, low confidence” and Car A will receive a higher recommendation ranking.

5. Final recommendation
	Each listing will contain:
	- A preference-match result
	- A risk score and risk category
	- A confidence score
	- Identified warning flags
	- An overall recommendation ranking
This allows users to compare multiple listings and make a more informed decision.
