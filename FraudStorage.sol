// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

contract FraudStorage {
    
    // Structure to store each prediction result
    struct PredictionRecord {
        uint256 amount;
        uint256 customerAge;
        uint256 transactionHour;
        bool isFraudulent;
        uint256 confidence;      // Confidence score (0-100)
        uint256 timestamp;        // When prediction was made
        string resultHash;        // Unique hash for this prediction
        string resultType;        // "GENUINE" or "FRAUD"
    }
    
    // Array to store all predictions
    PredictionRecord[] public predictions;
    
    // Mapping to check if hash exists (prevents duplicates)
    mapping(string => bool) public hashExists;
    
    // Mapping to quickly find prediction by hash
    mapping(string => uint256) public hashToIndex;
    
    // Events for frontend listening
    event NewPrediction(
        uint256 indexed index,
        string resultHash,
        string resultType,
        uint256 timestamp
    );
    
    event FraudAlert(
        uint256 indexed index,
        uint256 amount,
        uint256 confidence,
        uint256 timestamp
    );
    
    // Store a new prediction result
    function storePrediction(
        uint256 _amount,
        uint256 _customerAge,
        uint256 _transactionHour,
        bool _isFraudulent,
        uint256 _confidence,
        string memory _resultHash
    ) public returns (uint256) {
        
        // Prevent duplicate hashes
        require(!hashExists[_resultHash], "Hash already exists");
        
        // Determine result type
        string memory resultType = _isFraudulent ? "FRAUD" : "GENUINE";
        
        // Create new prediction record
        PredictionRecord memory newRecord = PredictionRecord({
            amount: _amount,
            customerAge: _customerAge,
            transactionHour: _transactionHour,
            isFraudulent: _isFraudulent,
            confidence: _confidence,
            timestamp: block.timestamp,
            resultHash: _resultHash,
            resultType: resultType
        });
        
        // Store in array
        predictions.push(newRecord);
        uint256 index = predictions.length - 1;
        
        // Update mappings
        hashExists[_resultHash] = true;
        hashToIndex[_resultHash] = index;
        
        // Emit events
        emit NewPrediction(index, _resultHash, resultType, block.timestamp);
        
        // Emit fraud alert if fraudulent
        if (_isFraudulent) {
            emit FraudAlert(index, _amount, _confidence, block.timestamp);
        }
        
        return index;
    }
    
    // Get total predictions count
    function getPredictionsCount() public view returns (uint256) {
        return predictions.length;
    }
    
    // Get prediction by index
    function getPredictionByIndex(uint256 _index) public view returns (
        uint256 amount,
        uint256 customerAge,
        uint256 transactionHour,
        bool isFraudulent,
        uint256 confidence,
        uint256 timestamp,
        string memory resultHash,
        string memory resultType
    ) {
        require(_index < predictions.length, "Prediction not found");
        
        PredictionRecord memory record = predictions[_index];
        return (
            record.amount,
            record.customerAge,
            record.transactionHour,
            record.isFraudulent,
            record.confidence,
            record.timestamp,
            record.resultHash,
            record.resultType
        );
    }
    
    // Get prediction by hash key
    function getPredictionByHash(string memory _hash) public view returns (
        uint256 amount,
        uint256 customerAge,
        uint256 transactionHour,
        bool isFraudulent,
        uint256 confidence,
        uint256 timestamp,
        string memory resultHash,
        string memory resultType
    ) {
        require(hashExists[_hash], "Hash not found");
        
        uint256 index = hashToIndex[_hash];
        return getPredictionByIndex(index);
    }
    
    // Get recent predictions (for dashboard)
    function getRecentPredictions(uint256 _count) public view returns (PredictionRecord[] memory) {
        uint256 length = _count;
        if (length > predictions.length) {
            length = predictions.length;
        }
        
        PredictionRecord[] memory recent = new PredictionRecord[](length);
        for (uint256 i = 0; i < length; i++) {
            recent[i] = predictions[predictions.length - 1 - i];
        }
        return recent;
    }
    
    // Get all fraud predictions
    function getFraudPredictions() public view returns (PredictionRecord[] memory) {
        uint256 fraudCount = 0;
        
        // Count frauds
        for (uint256 i = 0; i < predictions.length; i++) {
            if (predictions[i].isFraudulent) {
                fraudCount++;
            }
        }
        
        // Create array of frauds
        PredictionRecord[] memory frauds = new PredictionRecord[](fraudCount);
        uint256 currentIndex = 0;
        
        for (uint256 i = 0; i < predictions.length; i++) {
            if (predictions[i].isFraudulent) {
                frauds[currentIndex] = predictions[i];
                currentIndex++;
            }
        }
        
        return frauds;
    }
    
    // Get all genuine predictions
    function getGenuinePredictions() public view returns (PredictionRecord[] memory) {
        uint256 genuineCount = 0;
        
        // Count genuine
        for (uint256 i = 0; i < predictions.length; i++) {
            if (!predictions[i].isFraudulent) {
                genuineCount++;
            }
        }
        
        // Create array of genuine
        PredictionRecord[] memory genuine = new PredictionRecord[](genuineCount);
        uint256 currentIndex = 0;
        
        for (uint256 i = 0; i < predictions.length; i++) {
            if (!predictions[i].isFraudulent) {
                genuine[currentIndex] = predictions[i];
                currentIndex++;
            }
        }
        
        return genuine;
    }
    
    // Get statistics
    function getStatistics() public view returns (
        uint256 totalPredictions,
        uint256 totalFraud,
        uint256 totalGenuine,
        uint256 lastTimestamp,
        uint256 averageConfidence
    ) {
        totalPredictions = predictions.length;
        totalFraud = 0;
        totalGenuine = 0;
        uint256 totalConfidence = 0;
        
        for (uint256 i = 0; i < predictions.length; i++) {
            if (predictions[i].isFraudulent) {
                totalFraud++;
            } else {
                totalGenuine++;
            }
            totalConfidence += predictions[i].confidence;
        }
        
        lastTimestamp = predictions.length > 0 ? predictions[predictions.length - 1].timestamp : 0;
        averageConfidence = predictions.length > 0 ? totalConfidence / predictions.length : 0;
        
        return (totalPredictions, totalFraud, totalGenuine, lastTimestamp, averageConfidence);
    }
    
    // Verify if a hash exists
    function verifyHash(string memory _hash) public view returns (bool) {
        return hashExists[_hash];
    }
    
    // Get prediction by result type (FRAUD/GENUINE)
    function getPredictionsByType(string memory _type) public view returns (PredictionRecord[] memory) {
        bool isFraud = keccak256(abi.encodePacked(_type)) == keccak256(abi.encodePacked("FRAUD"));
        
        uint256 count = 0;
        for (uint256 i = 0; i < predictions.length; i++) {
            if (predictions[i].isFraudulent == isFraud) {
                count++;
            }
        }
        
        PredictionRecord[] memory result = new PredictionRecord[](count);
        uint256 currentIndex = 0;
        
        for (uint256 i = 0; i < predictions.length; i++) {
            if (predictions[i].isFraudulent == isFraud) {
                result[currentIndex] = predictions[i];
                currentIndex++;
            }
        }
        
        return result;
    }
}