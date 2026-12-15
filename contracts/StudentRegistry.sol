// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title Registre des etudiants
/// @notice Enregistre le nom et le prenom des etudiants sur la blockchain
///         avec controle d'acces administrateur, anti-doublon et pagination.
/// @dev Compiler avec EVM version "paris" (compatible Ganache & Polygon Amoy).
contract StudentRegistry {
    struct Student {
        string nom;
        string prenom;
    }

    address public owner;
    Student[] private students;
    mapping(bytes32 => bool) private studentExists;

    event StudentAdded(uint256 indexed id, string nom, string prenom, address indexed addedBy);
    event OwnershipTransferred(address indexed previousOwner, address indexed newOwner);

    modifier onlyOwner() {
        require(msg.sender == owner, "Seul l'administrateur peut effectuer cette action");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    /// @notice Transfere les droits d'administration a une nouvelle adresse.
    function transferOwnership(address newOwner) external onlyOwner {
        require(newOwner != address(0), "Adresse invalide");
        emit OwnershipTransferred(owner, newOwner);
        owner = newOwner;
    }

    /// @notice Enregistre un etudiant (nom + prenom), sans doublon exact.
    function addStudent(string calldata nom, string calldata prenom) external onlyOwner {
        require(bytes(nom).length > 0, "Nom obligatoire");
        require(bytes(prenom).length > 0, "Prenom obligatoire");

        bytes32 key = keccak256(abi.encodePacked(nom, "|", prenom));
        require(!studentExists[key], "Etudiant deja enregistre");

        studentExists[key] = true;
        students.push(Student(nom, prenom));
        emit StudentAdded(students.length - 1, nom, prenom, msg.sender);
    }

    /// @notice Retourne la liste complete des etudiants enregistres.
    function getStudents() external view returns (Student[] memory) {
        return students;
    }

    /// @notice Retourne une page d'etudiants (pagination pour grandes listes).
    function getStudentsPage(uint256 offset, uint256 limit) external view returns (Student[] memory) {
        uint256 total = students.length;
        if (offset >= total || limit == 0) {
            return new Student[](0);
        }
        uint256 end = offset + limit;
        if (end > total) {
            end = total;
        }
        Student[] memory page = new Student[](end - offset);
        for (uint256 i = offset; i < end; i++) {
            page[i - offset] = students[i];
        }
        return page;
    }

    /// @notice Retourne le nombre d'etudiants enregistres.
    function getStudentCount() external view returns (uint256) {
        return students.length;
    }
}
